"""Hauptfenster im gleichen Look wie der Splash. Weitere Seiten kommen als neue Datei ui/page_*.py (Modul mit NAV_KEY und
create(fenster), das ein Widget mit retranslate() liefert), ohne Änderung hier.
Während eines Scans bleibt die Ansicht stehen (kein Sprung in die Ergebnisse) und die Sprache ist gesperrt."""
from __future__ import annotations

import importlib
import pkgutil
from pathlib import Path

from PySide6.QtCore import QSize, Qt
from PySide6.QtGui import QGuiApplication
from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QListWidget,
    QListWidgetItem,
    QProgressBar,
    QPushButton,
    QScrollArea,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from conejito_fw.ui_qt.rail import row_height

from ..i18n.strings import get_lang, set_lang, t
from ..settings import save as save_settings
from .activity import short_activity
from .components_page import ComponentsPage
from .dialogs import AboutDialog
from .finding_detail import DetailLinker
from .footer_link import LinkFooter
from .heartbeat import Heartbeat
from .helppage import HelpPage
from .highlight import attach
from .navicons import RAIL_ITEM, RAIL_W, SIZE, RailDelegate, nav_icon
from .pages import ScanPage, SettingsPage
from .results_page import ResultsPage
from .uninstall import run_uninstall
from .widgets import CardWindow, load_rail_logo

BASE_KEYS = ("nav.scan", "nav.results", "nav.help", "nav.components", "nav.settings")
SCROLL_PAGES = frozenset({"ServicesPage", "ExportPage", "ComponentsPage", "SettingsPage"})
H2_LABELS = ("url_lbl", "profile_lbl", "focus_lbl", "hist_title", "local_title")


def _discover_pages(window) -> list[tuple[str, object]]:
    found = []
    for info in sorted(pkgutil.iter_modules([str(Path(__file__).parent)]), key=lambda i: i.name):
        if info.name.startswith("page_"):
            module = importlib.import_module(f"{__package__}.{info.name}")
            found.append((module.NAV_KEY, module.create(window)))
    return found


def _scrolled(page: QWidget) -> QScrollArea:
    """Seiten aus vielen untereinander stehenden Elementen bekommen bei kleinem Fenster einen Scrollbalken."""
    area = QScrollArea()
    area.setWidgetResizable(True)
    area.setFrameShape(QFrame.Shape.NoFrame)
    area.setWidget(page)
    area.viewport().setAutoFillBackground(False)
    page.setAutoFillBackground(False)
    return area


def _style_headings(pages: list) -> None:
    for page in pages:
        title = getattr(page, "title", None)
        if isinstance(title, QLabel):
            title.setObjectName("h1")
        for name in H2_LABELS:
            label = getattr(page, name, None)
            if isinstance(label, QLabel):
                label.setObjectName("h2")


class MainWindow(CardWindow):
    def __init__(self, settings: dict) -> None:
        super().__init__(with_lang=True)
        self.settings = settings
        self.resize(1040, 700)
        self.setMinimumSize(760, 520)
        self._prev = 0
        self._help_from = 0
        self._scan_running = False
        self.last_result = None

        self.scan = ScanPage(lambda: self.settings)
        self.results = ResultsPage()
        self.help = HelpPage()
        self.handbook, self.tech = self.help.handbook, self.help.tech
        self.components = ComponentsPage()
        self.settings_page = SettingsPage(settings)
        self.pages = [self.scan, self.results, self.help, self.components, self.settings_page]
        keys = list(BASE_KEYS)
        for key, page in _discover_pages(self):
            at = keys.index("nav.components") if key == "nav.dashboard" else len(keys)  # Dashboard direkt hinter Ergebnis/Hilfe
            keys.insert(at, key)
            self.pages.insert(at, page)
        keys.append("nav.about")
        self.nav_keys = tuple(keys)
        self.about_row = len(keys) - 1
        _style_headings(self.pages)
        self.scan.bar.setVisible(False)  # ein Balken für den ganzen Lauf: der in der Seitenleiste
        attach(self.tech.view)  # Syntax-Hervorhebung der Technik-Doku (das Handbuch bekommt sie in der Hilfe-Seite)
        self.detail = DetailLinker(self, lambda: self.last_result)  # Klick auf einen Befund: Erklärung

        self.nav = QListWidget()
        self.nav.setObjectName("nav")
        self.nav.setItemDelegate(RailDelegate(self.nav))
        self.nav.setIconSize(QSize(SIZE, SIZE))
        self.nav.setSpacing(0)
        self.nav.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.nav.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.nav.setMouseTracking(True)
        for _key in self.nav_keys:
            _item = QListWidgetItem("")
            _item.setIcon(nav_icon(_key))
            self.nav.addItem(_item)
        self.nav.item(self.nav_keys.index("nav.help")).setHidden(True)  # „Hilfe“ öffnet der Knopf in der Titelleiste
        shown = self.nav.count() - 1  # Qt zählt den versteckten Eintrag in der Höhe mit: Höhe selbst setzen
        self.nav.setFixedHeight(shown * row_height(self.nav.font()) + 2 * self.nav.frameWidth())
        self.uninstall_btn = QPushButton()
        self.uninstall_btn.setObjectName("railbtn")
        self.uninstall_btn.setIcon(nav_icon("uninstall", normal="#E57373", active="#FF8A80"))
        self.uninstall_btn.setIconSize(QSize(SIZE, SIZE))
        self.uninstall_btn.setFixedSize(RAIL_ITEM, RAIL_ITEM)
        self.uninstall_btn.clicked.connect(self.uninstall_all)
        self.side = side = QWidget()
        side.setFixedWidth(RAIL_W + 8)
        side_lay = QVBoxLayout(side)
        side_lay.setContentsMargins(0, 0, 0, 0)
        side_lay.setSpacing(8)
        self.live_box = QWidget()  # Anzeige eines laufenden Scans, auf jeder Seite sichtbar (Leiste unter dem Inhalt)
        live_lay = QHBoxLayout(self.live_box)
        live_lay.setContentsMargins(24, 0, 24, 6)
        live_lay.setSpacing(12)
        self.live_title = QLabel()
        self.live_title.setObjectName("h2")
        self.live_text = QLabel()
        self.live_text.setObjectName("muted")
        self.live_text.setTextFormat(Qt.TextFormat.PlainText)
        self.live_bar = QProgressBar()
        self.live_bar.setRange(0, 100)
        self.live_bar.setTextVisible(False)
        self.live_bar.setFixedWidth(220)
        for widget in (self.live_title, self.live_bar):
            live_lay.addWidget(widget)
        live_lay.addWidget(self.live_text, 1)
        self.live_box.setVisible(False)
        self.logo = QLabel()
        self.logo.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.logo.setAccessibleName("CLAUDIOS")
        pix = load_rail_logo()
        if pix is not None:
            self.logo.setPixmap(pix.scaledToWidth(RAIL_W - 8, Qt.TransformationMode.SmoothTransformation))
        else:
            self.logo.setText("CLAUDIOS")
            self.logo.setObjectName("logofallback")
        side_lay.addWidget(self.logo)
        side_lay.addWidget(self.nav)
        side_lay.addStretch(1)
        side_lay.addWidget(self.uninstall_btn, 0, Qt.AlignmentFlag.AlignHCenter)

        self.stack = QStackedWidget()
        for page in self.pages:
            self.stack.addWidget(_scrolled(page) if type(page).__name__ in SCROLL_PAGES else page)
        self.footer = LinkFooter()

        middle = QHBoxLayout()
        middle.setContentsMargins(16, 8, 16, 8)
        middle.setSpacing(16)
        middle.addWidget(side)
        middle.addWidget(self.stack, 1)
        self.body.addLayout(middle, 1)
        self.body.addWidget(self.live_box)
        self.body.addWidget(self.footer)

        self.titlebar.langChanged.connect(self.set_language)
        self.titlebar.helpRequested.connect(self.show_help)
        self.help.closeRequested.connect(self.close_help)
        self.footer.clicked.connect(self.show_about)
        self.nav.currentRowChanged.connect(self._on_nav)
        self.scan.scan_finished.connect(self._on_result)
        self.scan.activity.connect(self._on_activity)
        self.scan.running_changed.connect(self._on_running)
        self.titlebar.set_lang(get_lang())
        self.retranslate()
        self._heartbeat = Heartbeat(self)  # Wächter gegen Einfrieren (nur mit Absturz-Spur aktiv)
        self.nav.setCurrentRow(0)
        self._fit_to_rail()

    def _fit_to_rail(self) -> None:
        """Das Fenster ist so hoch, dass alle Einträge der Leiste (bis „Info“) und der Knopf darunter sichtbar sind, höchstens so
        hoch wie der Bildschirm."""
        screen = self.screen() or QGuiApplication.primaryScreen()
        limit = screen.availableGeometry().height() - 24 if screen is not None else 10_000
        need = (self.side.sizeHint().height() + self.titlebar.sizeHint().height() + self.footer.sizeHint().height() + 72)
        self.setMinimumSize(760, min(max(520, need), limit))
        self.resize(1040, min(max(700, need + 40), limit))

    def _attach_details(self) -> None:
        self.detail.attach_panel(self.results.table, self.results.explain)  # Spalte rechts statt Dialog
        for page in self.pages:
            if type(page).__name__ != "ComponentsPage":
                self.detail.attach(page)

    def retranslate(self) -> None:
        self.setWindowTitle(t("app.title"))
        self.titlebar.set_help_text(t("nav.help"))
        for index, key in enumerate(self.nav_keys):
            self.nav.item(index).setText(t(key))
            self.nav.item(index).setToolTip(t(key))
        self.uninstall_btn.setToolTip(t("app.uninstall"))
        self.uninstall_btn.setAccessibleName(t("app.uninstall"))
        self.live_title.setText(t("nav.running"))
        for page in self.pages:
            page.retranslate()
        self.footer.retranslate()
        self._attach_details()

    def set_language(self, lang: str) -> None:
        if self._scan_running:  # ein Wechsel mitten im Scan baut alle Seiten neu auf und lässt das Programm hängen
            return
        set_lang(lang)
        self.settings["language"] = lang
        save_settings(self.settings)
        self.titlebar.set_lang(lang)
        self.retranslate()

    def show_help(self) -> None:
        help_row = self.nav_keys.index("nav.help")
        if self._prev != help_row:
            self._help_from = self._prev  # dorthin führt das Schließen-Kreuz zurück
        self.nav.setCurrentRow(help_row)

    def close_help(self) -> None:
        self.nav.setCurrentRow(self._help_from)

    def show_about(self) -> None:
        AboutDialog(self).exec()

    def uninstall_all(self) -> None:
        run_uninstall(self)

    def _on_nav(self, row: int) -> None:
        if row == self.about_row:
            self.show_about()
            self.nav.blockSignals(True)
            self.nav.setCurrentRow(self._prev)
            self.nav.blockSignals(False)
            return
        if row >= 0:
            self._prev = row
            self.stack.setCurrentIndex(row)
            self._attach_details()  # Seiten bauen ihre Listen teils erst beim Anzeigen

    def _on_running(self, running: bool) -> None:
        self._scan_running = running
        self.live_box.setVisible(running)
        for button in self.titlebar._lang_buttons.values():  # noqa: SLF001 – Flaggen sind im Scan gesperrt
            button.setEnabled(not running)
        if running:
            self.live_bar.setValue(0)
            self.live_text.setText("")
            self.results.mark_running()
        else:
            self.results.hide_live()

    def _on_activity(self, message: str, percent: int, _kind: str) -> None:
        self.live_bar.setValue(percent)
        self.live_text.setText(short_activity(message))

    def _on_result(self, result) -> None:
        self.last_result = result
        self.results.show_result(result)
        self._attach_details()
        self.nav.setCurrentRow(1)  # erst nach dem Ende des Scans in die Ergebnisse wechseln

    def closeEvent(self, event) -> None:  # noqa: N802
        for page in self.pages:
            stop = getattr(page, "shutdown", None)
            if callable(stop):
                stop()
        super().closeEvent(event)
