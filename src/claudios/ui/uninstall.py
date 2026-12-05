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


# Einstellungen und Berichte: werden nur entfernt, wenn der Nutzer das bei der Rückfrage bestätigt (Mac).
KEEPABLE_KEYS = ("config", "reports")


def remove_app_data(folder: Path, platform: str, keep: Path | None = None) -> bool:
    """macOS hat keinen Deinstaller: der ganze Ordner ~/Library/Application Support/CLAUDIOS wird hier entfernt,
    außer dem Ordner keep (Einstellungen), den der Nutzer behalten hat.
    Unter Windows erledigt das der Deinstaller (Inno, UninstallDelete), dort bleibt der Ordner unangetastet.
    Gibt False zurück, wenn etwas nicht entfernt werden konnte."""
    if platform != "darwin":
        return True
    if keep is None:
        try:
            shutil.rmtree(folder)
        except FileNotFoundError:
            pass
        except OSError:
            return False
        return not folder.exists()
    try:
        children = list(folder.iterdir())
    except FileNotFoundError:
        return True
    except OSError:
        return False
    complete = True
    for child in children:
        if child == keep:
            continue
        try:
            if child.is_dir() and not child.is_symlink():
                shutil.rmtree(child)
            else:
                child.unlink()
        except FileNotFoundError:
            pass
        except OSError:
            complete = False
    return complete


def perform_removal(keep_data: bool = False) -> list[str]:
    """Entfernt die Werkzeuge, den Cache und die Protokolle. Ohne keep_data auch Einstellungen, Berichte, Verlauf und
    API-Schlüssel. Gibt die Namen der Teile zurück, die nicht entfernt werden konnten."""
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
    keep = paths.config_dir() if keep_data else None
    if not remove_app_data(paths.data_dir(), sys.platform, keep):
        failed.append("daten")
    return failed


def _close_logging() -> None:
    crashlog.shutdown()  # sonst hält Windows die Absturz-Spur offen
    root = logging.getLogger()
    for handler in list(root.handlers):
        handler.close()
        root.removeHandler(handler)


def run_uninstall(window) -> None:
    mac = sys.platform == "darwin"
    answer = QMessageBox.warning(window, t("app.uninstall"), t("app.uninstall.confirm.mac" if mac else "app.uninstall.confirm"),
                                 QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                                 QMessageBox.StandardButton.No)
    if answer != QMessageBox.StandardButton.Yes:
        return
    keep_data = False
    if mac:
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
    QProcess.startDetached(str(uninstaller), [])
    QApplication.quit()
