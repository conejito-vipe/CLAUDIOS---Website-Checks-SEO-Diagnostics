"""Seite 'Dashboard': Stand aller geprüften Websites aus dem Verlauf (Wertung, Verlauf, Vergleich zur Prüfung davor, Hinweise).
Rechnen: conejito_fw.dashboard, Anzeige: conejito_fw.ui_qt.dashboard (CONEJITO Framework, zur Laufzeit eingebunden).
Füllt sich bei jedem fertigen Scan (window.scan.scan_finished) und über 'Aktualisieren'."""
from __future__ import annotations

from pathlib import Path

from PySide6.QtWidgets import QFileDialog, QMessageBox, QVBoxLayout, QWidget

from conejito_fw import dashboard
from conejito_fw.ui_qt.dashboard import DashboardView

from ..i18n.strings import get_lang, t
from ..report import history
from .dialogs import error_info, show_error

NAV_KEY = "nav.dashboard"
TEXT_KEYS = ("title", "refresh", "empty", "tile.sites", "tile.runs", "tile.fixed", "tile.crit", "lvl.crit", "lvl.warn", "lvl.ok",
             "c.crit", "c.warn", "c.info", "scans", "fixed", "last", "score", "compare", "hint.stale", "more", "export", "delete",
             "sev.crit", "sev.warn", "sev.info")


class DashboardPage(QWidget):
    def __init__(self) -> None:
        super().__init__()
        self.view = DashboardView()
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.addWidget(self.view)
        self.view.refreshRequested.connect(self.refresh)
        self.view.exportRequested.connect(self.export_csv)
        self.view.deleteRequested.connect(self.delete_site)
        self.retranslate()

    def retranslate(self) -> None:
        self.view.set_texts({key: t("dash." + key) for key in TEXT_KEYS})
        self.refresh()

    def refresh(self, *_args) -> None:
        self.view.set_data(dashboard.build(history.all_runs(get_lang())))

    def export_csv(self, site: str) -> None:
        name = (site or "claudios-dashboard").replace("/", "-")
        path, _filter = QFileDialog.getSaveFileName(self, t("dash.export"), str(Path.home() / f"{name}.csv"), "CSV (*.csv)")
        if not path:
            return
        try:
            Path(path).write_text(dashboard.export_csv(self.view.dash, site), "utf-8-sig", newline="")
        except Exception as exc:  # noqa: BLE001
            show_error(self, error_info(exc))

    def delete_site(self, site: str) -> None:
        if QMessageBox.question(self, t("dash.title"), t("dash.delete_ask", site=site)) != QMessageBox.StandardButton.Yes:
            return
        history.delete_host(site)
        self.refresh()

    def showEvent(self, event) -> None:  # noqa: N802 (Qt-Name)
        super().showEvent(event)
        self.refresh()


def create(window) -> DashboardPage:
    page = DashboardPage()
    signal = getattr(getattr(window, "scan", None), "scan_finished", None)
    if signal is not None:
        signal.connect(page.refresh)
    return page
