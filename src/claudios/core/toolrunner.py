"""Startet externe Prüfwerkzeuge: nie über eine Shell, mit Argumentliste, Zeit- und Ausgabelimit,
bereinigter Umgebung. Das Programm muss im Werkzeugordner liegen.
Im Scan gelten für Browser, ZAP und sslyze ein Gesamtbudget und eine Mindestpause (core/toolbudget.py)."""
from __future__ import annotations

import os
import subprocess
import threading
import time
from dataclasses import dataclass
from pathlib import Path

from .. import paths
from .errors import ClaudiosError, ErrorCode as E
from .limits import LIMITS
from .toolbudget import acquire, release

_KEEP_ENV = ("SystemRoot", "SYSTEMROOT", "TEMP", "TMP", "PATHEXT")


@dataclass(frozen=True)
class ToolResult:
    returncode: int
    stdout: str
    stderr: str
    truncated: bool


def ensure_in_tools(program: Path | str, root: Path | None = None) -> None:
    """Verhindert, dass beliebige Programme gestartet werden (kein Auflösen von Symlinks, nur Pfadvergleich)."""
    base = Path(os.path.abspath(root or paths.tools_dir()))
    target = Path(os.path.abspath(program))
    if base not in target.parents:
        raise ClaudiosError(E.TOOL_FAILED, reason="program outside of the tools folder")


def _env(extra: dict[str, str] | None) -> dict[str, str]:
    env = {key: os.environ[key] for key in _KEEP_ENV if key in os.environ}
    env.update(extra or {})
    return env


def _decode(data: bytes, limit: int) -> tuple[str, bool]:
    return data[:limit].decode("utf-8", errors="replace"), len(data) > limit


def _drain(pipe, keep: bytearray, limit: int) -> None:
    """Liest bis zum Ende, behält aber höchstens limit + 1 Bytes (das eine zeigt, dass abgeschnitten wurde)."""
    with pipe:
        while chunk := pipe.read1(65536):
            keep += chunk[:max(0, limit + 1 - len(keep))]


def _execute(args: list[str], *, cwd: str, env: dict[str, str], timeout: float, limit: int) -> tuple[int, bytes, bytes]:
    """Wie subprocess.run mit capture_output, aber mit begrenztem Speicher. Wirft bei Zeitüberschreitung TimeoutExpired."""
    deadline = time.monotonic() + timeout
    out, err = bytearray(), bytearray()
    proc = subprocess.Popen(args, cwd=cwd, env=env, stdout=subprocess.PIPE, stderr=subprocess.PIPE, shell=False,
                            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    readers = [threading.Thread(target=_drain, args=(pipe, keep, limit), daemon=True)
               for pipe, keep in ((proc.stdout, out), (proc.stderr, err))]
    try:
        for reader in readers:
            reader.start()
        for reader in readers:
            reader.join(max(0.0, deadline - time.monotonic()))
            if reader.is_alive():
                raise subprocess.TimeoutExpired(args, timeout)
        code = proc.wait(max(0.0, deadline - time.monotonic()))
    except BaseException:
        proc.kill()
        proc.wait()
        raise
    return code, bytes(out), bytes(err)


def run_tool(args: list, *, cwd: Path | str, timeout: float | None = None, root: Path | None = None,
             extra_env: dict[str, str] | None = None) -> ToolResult:
    ensure_in_tools(args[0], root)
    slot = acquire(args)  # nur im Scan und nur für Browser, ZAP, sslyze: Gesamtbudget und Mindestpause
    wanted = timeout or LIMITS.tool_timeout_seconds
    try:
        code, raw_out, raw_err = _execute([str(a) for a in args], cwd=str(cwd), env=_env(extra_env),
                                          timeout=slot.cap(wanted) if slot else wanted, limit=LIMITS.tool_output_max)
    except subprocess.TimeoutExpired:
        raise ClaudiosError(E.TOOL_FAILED, reason="timeout") from None
    except OSError as exc:
        raise ClaudiosError(E.TOOL_FAILED, reason=type(exc).__name__) from None
    finally:
        release(slot)
    out, cut_out = _decode(raw_out, LIMITS.tool_output_max)
    err, cut_err = _decode(raw_err, LIMITS.tool_output_max)
    return ToolResult(code, out, err, cut_out or cut_err)
