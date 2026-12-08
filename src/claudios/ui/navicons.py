"""Symbole der Navigationsleiste (Entwurf B): schmale Icon-Leiste mit Beschriftung unter dem Symbol. Die Symbole sind
Strichgrafiken (SVG-Pfade), die zur Laufzeit in der Farbe des Zustands gezeichnet werden. Zeichnen und Maße kommen aus
conejito_fw/ui_qt/rail.py (CONEJITO Framework, zur Laufzeit eingebunden)."""
from __future__ import annotations

from PySide6.QtGui import QIcon

from conejito_fw.ui_qt import rail
from conejito_fw.ui_qt.rail import RAIL_W, SIZE  # noqa: F401 (RAIL_W: Breite der Leiste, von hier aus weitergereicht)

from .theme import MUTED, ORANGE_HI, ORANGE_SOFT, SURFACE2

RAIL_ITEM = 48  # Kantenlänge des Knopfes unter der Leiste (Deinstallieren)
PATHS = {
    "nav.scan": "M21 21l-4.3-4.3M11 18a7 7 0 1 0 0-14 7 7 0 0 0 0 14z",
    "nav.results": "M4 20V10M10 20V4M16 20v-7M22 20H2",
    "nav.findings": "M8 6h13M8 12h13M8 18h13M3 6h.01M3 12h.01M3 18h.01",
    "nav.services": "M12 21a9 9 0 1 0 0-18 9 9 0 0 0 0 18zM3 12h18M12 3c2.5 2.7 3.8 5.7 3.8 9S14.5 18.3 12 21c-2.5-2.7-3.8-5.7-3.8-9S9.5 5.7 12 3z",
    "nav.gsc": "M3 17l6-6 4 4 8-8M15 7h6v6",
    "nav.dashboard": "M3 3h8v10H3zM13 3h8v6h-8zM13 11h8v10h-8zM3 15h8v6H3z",
    "nav.components": "M21 8l-9-5-9 5v8l9 5 9-5V8zM3 8l9 5 9-5M12 13v8",
    "nav.export": "M12 3v12M7 10l5 5 5-5M4 21h16",
    "nav.settings": "M4 6h10M18 6h2M4 12h4M12 12h8M4 18h12M14 4v4M8 10v4M16 16v4",
    "nav.help": "M4 5a2 2 0 0 1 2-2h13v16H6a2 2 0 0 0-2 2V5zM19 19v2H6",
    "nav.about": "M12 21a9 9 0 1 0 0-18 9 9 0 0 0 0 18zM12 11v5M12 8h.01",
    "uninstall": "M4 7h16M10 11v6M14 11v6M6 7l1 13h10l1-13M9 7V4h6v3",
}
FALLBACK = "M12 12h.01"


def nav_icon(key: str, normal: str = MUTED, active: str = ORANGE_HI, size: int = SIZE) -> QIcon:
    return rail.nav_icon(PATHS.get(key, FALLBACK), normal, active, size)


class RailDelegate(rail.RailDelegate):
    """Eintrag der Leiste in den Farben von CLAUDIOS."""

    def __init__(self, parent=None) -> None:
        super().__init__(parent, selected_bg=ORANGE_SOFT, hover_bg=SURFACE2, active=ORANGE_HI, muted=MUTED)
