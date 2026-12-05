"""Deinstallation aus dem Programm: entfernt Komponenten, Cache, Protokolldateien, Einstellungen, Berichte, den Verlauf
und gespeicherte API-Schlüssel und startet danach den Deinstaller von Inno Setup (unins000.exe im Programmordner).
Das Scan-Protokoll (audit.jsonl) und sein Kontrollwert bleiben bewusst erhalten: sonst würde eine Neuinstallation die
Tageslimits zurücksetzen oder die 3-Stunden-Sperre auslösen."""
from __future__ import annotations

import logging
import shutil
import sys
from pathlib import Path

from PySide6.QtCore import QProcess
from PySide6.QtWidgets import QApplication, QMessageBox

from .. import paths
from ..components import manager
from ..core import apikeys, crashlog
from ..i18n.strings import t
from ..report import history


def display_folder() -> str:
    """Der Datenordner, wie ihn das System nennt (für die Meldung bei nicht entfernten Teilen)."""
    return "~/Library/Application Support/CLAUDIOS" if sys.platform == "darwin" else "%LOCALAPPDATA%\\CLAUDIOS"


def uninstaller_path(exe: Path | None = None, frozen: bool | None = None) -> Path | None:
    is_frozen = bool(getattr(sys, "frozen", False)) if frozen is None else frozen
    if not is_frozen:
        return None
    path = Path(exe or sys.executable).parent / "unins000.exe"
    return path if path.is_file() else None


# Einstellungen und Berichte: werden nur entfernt, wenn der Nutzer das bei der Rückfrage bestätigt.
KEEPABLE_KEYS = ("config", "reports")


def audit_log_path() -> Path:
    """Das Scan-Protokoll (Tageslimits). Es bleibt bei jeder Deinstallation erhalten, sonst würde eine Neuinstallation
    die Limits zurücksetzen oder die 3-Stunden-Sperre auslösen."""
    return paths.logs_dir() / "audit.jsonl"


def _clear(path: Path, keep: frozenset[Path]) -> bool:
    """Entfernt path, außer den Pfaden in keep und ihren Ordnern. Ordner mit geschützten Dateien bleiben stehen."""
    if path in keep:
        return True
    if path.is_dir() and not path.is_symlink():
        if any(k == path or path in k.parents for k in keep):
            complete = True
            for child in list(path.iterdir()):
                complete = _clear(child, keep) and complete
            return complete
        shutil.rmtree(path)
        return True
    path.unlink()
    return True


def remove_app_data(folder: Path, platform: str, keep: frozenset[Path] = frozenset()) -> bool:
    """macOS hat keinen Deinstaller: der Ordner ~/Library/Application Support/CLAUDIOS wird hier entfernt, außer den
    Pfaden in keep (Scan-Protokoll, Einstellungen bei Nein). Unter Windows erledigt das der Deinstaller (Inno, Vorlage
    mit KeepAuditLog und PersonalDir); dort bleibt der Ordner unangetastet.
    Gibt False zurück, wenn etwas nicht entfernt werden konnte."""
    if platform != "darwin":
        return True
    try:
        if not folder.exists():
            return True
        return _clear(folder, frozenset(keep))
    except FileNotFoundError:
        return True
    except OSError:
        return False


def perform_removal(keep_data: bool = False) -> list[str]:
    """Entfernt die Werkzeuge, den Cache und die Protokolle. Ohne keep_data auch Einstellungen, Berichte, Verlauf und
    API-Schlüssel. Das Scan-Protokoll bleibt immer. Gibt die Namen der Teile zurück, die nicht entfernt werden konnten."""
    failed: list[str] = []
    try:
        keys = [item.key for item in manager.uninstall_items()
                if not (keep_data and item.key in KEEPABLE_KEYS)]
    except Exception:  # noqa: BLE001
        keys, failed = [], ["components"]
    if keys:
        failed += [key for key, error in manager.uninstall(keys).items() if error]
    if not keep_data:
        try:
            history.delete_all()
        except Exception:  # noqa: BLE001
            failed.append("history")
        for service in apikeys.KNOWN:
            try:
                apikeys.delete(service)
            except Exception:  # noqa: BLE001
                failed.append(f"apikey:{service}")
    keep = {audit_log_path()} | ({paths.config_dir()} if keep_data else set())
    if not remove_app_data(paths.data_dir(), sys.platform, frozenset(keep)):
        failed.append("daten")
    return failed


def _close_logging() -> None:
    crashlog.shutdown()  # sonst hält Windows die Absturz-Spur offen
    root = logging.getLogger()
    for handler in list(root.handlers):
        handler.close()
        root.removeHandler(handler)


def run_uninstall(window) -> None:
    answer = QMessageBox.warning(window, t("app.uninstall"), t("app.uninstall.confirm"),
                                 QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                                 QMessageBox.StandardButton.No)
    if answer != QMessageBox.StandardButton.Yes:
        return
    # Rückfrage: Standard ist Nein, also bleiben Einstellungen und Verlauf erhalten, wenn der Nutzer nur bestätigt.
    choice = QMessageBox.question(window, t("app.uninstall"), t("app.uninstall.keep.question"),
                                  QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                                  QMessageBox.StandardButton.No)
    keep_data = choice != QMessageBox.StandardButton.Yes
    for page in getattr(window, "pages", []):
        stop = getattr(page, "shutdown", None)
        if callable(stop):
            stop()
    _close_logging()
    failed = perform_removal(keep_data=keep_data)
    if failed:
        QMessageBox.warning(window, t("app.uninstall"), t("app.uninstall.partial", items=", ".join(failed), folder=display_folder()))
    uninstaller = uninstaller_path()
    if uninstaller is None:
        QMessageBox.information(window, t("app.uninstall"), t("app.uninstall.manual.mac" if sys.platform == "darwin" else "app.uninstall.manual"))
        return
    # /SILENT: der Deinstaller fragt nicht noch einmal, die Entscheidung oben gilt (Vorlage: UninstallSilent)
    QProcess.startDetached(str(uninstaller), ["/SILENT"])
    QApplication.quit()
