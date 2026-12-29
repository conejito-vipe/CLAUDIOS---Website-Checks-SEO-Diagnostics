"""Regressionstests zur Sicherheitsprüfung: Tooltip ohne HTML, Schwärzung zusammengesetzter Namen, begrenzte Werkzeugausgabe,
feste Paketversionen in den Workflows."""
from __future__ import annotations

import re
import subprocess
import sys
import time
from pathlib import Path

import pytest

from claudios.core import toolrunner
from claudios.core.redact import redact_text

ROOT = Path(__file__).resolve().parent.parent
WORKFLOWS = ROOT / ".github" / "workflows"


@pytest.fixture
def qapp():
    pytest.importorskip("PySide6")
    from PySide6.QtWidgets import QApplication

    return QApplication.instance() or QApplication([])


def test_tooltips_show_page_text_literally(qapp):
    from PySide6.QtGui import QTextDocument

    from claudios.ui.linktext import plain_tooltip

    text = '<img src="//192.0.2.1/s/x.png"> & "a"\nhttps://example.com/'
    doc = QTextDocument()
    doc.setHtml(plain_tooltip(text))
    assert doc.toPlainText().replace("\u2028", "\n") == text and "<img" not in doc.toHtml()


def test_tooltips_from_data_always_use_the_safe_helper():
    for path in (ROOT / "src" / "claudios" / "ui").glob("*.py"):
        for line in path.read_text("utf-8").splitlines():
            if "setToolTip(" in line:
                assert re.search(r"setToolTip\((plain_tooltip\(|t\(|PROFILE_URL\)|LANG_NAMES\[)", line), f"{path.name}: {line.strip()}"


@pytest.mark.parametrize("text", [
    "access_token=abcdef", "refresh_token: abcdef", "db_password=abcdef", "DB_PASSWORD=abcdef", "secret_key=abcdef", "api_key_live=abcdef",
    "PHPSESSID=abcdef", "session_id=abcdef", '"accessToken": "abcdef"', "accessTokenValue=abcdef", "csrftoken=abcdef", "x-api-key: abcdef",
    "token=abcdef", "client_secret='abcdef'", "see https://example.com/?a=1&access_token=abcdef", "url=https://h.example/?token=abcdef",
    "Authorization: Basic abcdef", "aws_secret_access_key = abcdef", "tokens: abcdef"])
def test_compound_secret_names_are_redacted(text):
    assert "abcdef" not in redact_text(text) and "***" in redact_text(text)


@pytest.mark.parametrize("text", ["secretary: Miller", "tokenizer=fast", "keyboard: german", "title: password rules", "author=smith",
                                  "https://example.com/a?b=c", "Line 12: Expected token"])
def test_harmless_names_stay_readable(text):
    assert redact_text(text) == text


@pytest.mark.parametrize("text", ["token" * 60_000, "token_" * 50_000, "a=" * 100_000, "a " * 100_000, "a" + " " * 200_000, "token=" * 40_000,
                                  "-" * 200_000])
def test_redaction_stays_linear(text):
    start = time.perf_counter()
    redact_text(text)
    assert time.perf_counter() - start < 2.0


def _execute(code: str, timeout: float = 20.0, limit: int = 1000):
    return toolrunner._execute([sys.executable, "-c", code], cwd=str(ROOT), env=toolrunner._env(None), timeout=timeout, limit=limit)


def test_tool_output_is_bounded_and_the_tool_still_finishes():
    code, out, err = _execute("import sys; sys.stdout.write('x' * 5_000_000); sys.stderr.write('short'); sys.exit(3)")
    assert code == 3 and len(out) == 1001 and err == b"short"


def test_a_tool_that_hangs_is_stopped():
    start = time.monotonic()
    with pytest.raises(subprocess.TimeoutExpired):
        _execute("import time; time.sleep(60)", timeout=1.0)
    assert time.monotonic() - start < 15


def test_own_workflows_install_only_locked_packages_and_never_keep_the_token():
    for path in WORKFLOWS.glob("*.yml"):
        text = path.read_text("utf-8")
        if path.name == "release.yml":  # Vorlage des Frameworks, nur dort änderbar
            continue
        assert text.count("actions/checkout@") == text.count("persist-credentials: false"), path.name
        if "contents: write" in text:
            for line in re.findall(r"^.*\bpip install\b.*$", text, re.M):
                assert "--require-hashes" in line, f"{path.name}: {line.strip()}"


def test_the_build_lock_covers_the_program():
    lock = (ROOT / "tools" / "requirements" / "build.txt").read_text("utf-8")
    pinned = {name.lower().replace("_", "-") for name in re.findall(r"^([\w.-]+)==", lock, re.M)}
    project = (ROOT / "pyproject.toml").read_text("utf-8")
    wanted = re.findall(r'"([\w-]+)(?:\[\w+\])?>=', project.split("dev = ")[0])
    assert len(wanted) >= 7 and {name.lower() for name in wanted} | {"pyinstaller"} <= pinned
    text = (ROOT / "tools" / "ci.py").read_text("utf-8")
    assert text.index("    install_locked()\n") < text.index('"PyInstaller", *opts')


def test_mirroring_vnu_never_becomes_the_latest_release():
    """Der Updater fragt releases/latest ab: dort darf nur das Programm stehen."""
    assert '"--latest=false"' in (ROOT / "tools" / "mirror_vnu.py").read_text("utf-8")


def test_github_forms_and_workflows_are_valid_yaml():
    yaml = pytest.importorskip("yaml")
    for path in (ROOT / ".github").rglob("*.yml"):
        assert isinstance(yaml.safe_load(path.read_text("utf-8")), dict), path.name
