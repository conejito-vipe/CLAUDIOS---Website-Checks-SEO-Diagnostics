"""Farben und Stil (Entwurf B): dunkel, ein orangefarbener Akzent. Texte auf dem Akzent sind dunkel (Kontrast).

Die Farben stehen in ui/custom.css (Programmfarben, je Programm eigene Datei; das CONEJITO Framework legt sie nicht fest).
Die Werte unten sind nur der Rückfall, falls die Datei fehlt oder ein Eintrag nicht lesbar ist."""
import os
import re

_FALLBACK = {
    "bg": "#0F141A", "bg-deep": "#0B0F14", "surface": "#171E26", "surface2": "#1E2833", "line": "#243040", "line2": "#2F3D4F",
    "orange": "#EE6A12", "orange-hi": "#FF8A3D", "on-orange": "#1B1005", "orange-soft": "#2A2017",
    "ink": "#E6EBF1", "muted": "#9AA7B5", "disabled": "#6F7C8A",
}
CUSTOM_CSS = os.path.join(os.path.dirname(os.path.abspath(__file__)), "custom.css")


def load_custom(path: str = CUSTOM_CSS) -> dict:
    """Farben aus custom.css (--name: #rrggbb); fehlende Einträge kommen aus dem Rückfall."""
    out = dict(_FALLBACK)
    try:
        with open(path, encoding="utf-8") as fh:
            text = re.sub(r"/\*.*?\*/", "", fh.read(), flags=re.S)
    except OSError:
        return out
    for k, v in re.findall(r"--([a-z0-9-]+)\s*:\s*(#[0-9A-Fa-f]{6})\b", text):
        if k in out:
            out[k] = v.upper()
    return out


_C = load_custom()
BG = _C["bg"]                # Fenster
BG_DEEP = _C["bg-deep"]      # Eingabefelder, Titelleiste, Codefenster
SURFACE = _C["surface"]      # Karten
SURFACE2 = _C["surface2"]    # Schaltflächen, Hover
LINE = _C["line"]            # feine Rahmen
LINE2 = _C["line2"]          # Rahmen von Eingaben und Schaltflächen
ORANGE = _C["orange"]
ORANGE_HI = _C["orange-hi"]
ON_ORANGE = _C["on-orange"]  # Text auf dem Akzent
ORANGE_SOFT = _C["orange-soft"]  # gewählter Eintrag der Navigation
INK = _C["ink"]
MUTED = _C["muted"]
DISABLED = _C["disabled"]
TRACK = LINE

_TEMPLATE = """
QFrame#card { background: %BG%; border: 1px solid %LINE%; border-radius: 14px; }
QWidget { font-family: 'Segoe UI', '.AppleSystemUIFont', 'Helvetica Neue', sans-serif; font-size: 13px; color: %INK%; }
QToolTip { background: %SURFACE2%; color: %INK%; border: 1px solid %LINE2%; padding: 4px 8px; }
QLabel#pill { background: %ORANGE%; color: %ON_ORANGE%; font-weight: 700; padding: 3px 12px; border-radius: 8px; }
QLabel#muted { color: %MUTED%; }
QLabel#logofallback { font-size: 54px; font-weight: 800; color: %ORANGE%; }
QFrame#panel { background: %SURFACE%; border: 1px solid %LINE%; border-radius: 14px; }
QFrame#dashcard, QFrame#dashtile { background: %SURFACE%; border: 1px solid %LINE%; border-radius: 12px; }
QFrame#dashcard QLabel, QFrame#dashtile QLabel { background: transparent; }
QFrame#infoitem { background: transparent; border: none; border-left: 3px solid %ORANGE%; }
QPushButton { background: %SURFACE2%; border: 1px solid %LINE2%; border-radius: 8px; padding: 6px 14px; color: %INK%; }
QPushButton:hover { border-color: %ORANGE%; }
QPushButton:disabled { color: %DISABLED%; background: %SURFACE%; border-color: %LINE%; }
QPushButton#primary { background: %ORANGE%; color: %ON_ORANGE%; border: none; font-weight: 700; padding: 8px 18px; }
QPushButton#primary:hover { background: %ORANGE_HI%; }
QPushButton#primary:disabled { background: #4A3322; color: #9C8068; }
QPushButton#winbtn { border: none; background: transparent; font-size: 16px; padding: 4px 10px; }
QPushButton#winbtn:hover { background: %LINE%; border-radius: 6px; }
QPushButton#langbtn { border: none; background: transparent; padding: 3px 8px; font-weight: 600; color: %MUTED%; }
QPushButton#langbtn:checked { color: %ORANGE_HI%; }
QProgressBar { background: %TRACK%; border: none; border-radius: 2px; max-height: 4px; min-height: 4px; }
QProgressBar::chunk { background: %ORANGE%; border-radius: 2px; }
QListWidget#nav { background: transparent; border: none; outline: none; padding: 0; margin: 0; }
QLineEdit, QComboBox, QPlainTextEdit, QTextBrowser, QTextEdit, QTableWidget, QTreeWidget, QListWidget {
    background: %BG_DEEP%; border: 1px solid %LINE2%; border-radius: 8px; padding: 6px; color: %INK%;
    selection-background-color: %ORANGE%; selection-color: %ON_ORANGE%; }
QLineEdit:focus, QComboBox:focus, QPlainTextEdit:focus { border-color: %ORANGE%; }
QLineEdit:disabled, QComboBox:disabled { color: %DISABLED%; background: %SURFACE%; }
QComboBox QAbstractItemView { background: %SURFACE2%; color: %INK%; border: 1px solid %LINE2%;
    selection-background-color: %ORANGE%; selection-color: %ON_ORANGE%; }
QHeaderView::section { background: %SURFACE2%; color: %INK%; border: none; padding: 6px; font-weight: 600; }
QTableWidget { gridline-color: %LINE%; }
QCheckBox::indicator { width: 16px; height: 16px; border: 1.5px solid %MUTED%; border-radius: 4px; background: %BG_DEEP%; }
QCheckBox::indicator:checked { background: %ORANGE%; border-color: %ORANGE%; }
QCheckBox::indicator:hover { border-color: %ORANGE%; }
QTabWidget::pane { border: 1px solid %LINE%; border-radius: 8px; top: -1px; }
QTabBar::tab { background: transparent; color: %MUTED%; padding: 8px 16px; border: none; border-bottom: 2px solid transparent; }
QTabBar::tab:selected { color: %INK%; border-bottom: 2px solid %ORANGE%; }
QTabBar::tab:hover { color: %INK%; }
QScrollBar:vertical { background: transparent; width: 10px; margin: 0; }
QScrollBar::handle:vertical { background: %LINE2%; border-radius: 5px; min-height: 30px; }
QScrollBar::handle:vertical:hover { background: %MUTED%; }
QScrollBar:horizontal { background: transparent; height: 10px; margin: 0; }
QScrollBar::handle:horizontal { background: %LINE2%; border-radius: 5px; min-width: 30px; }
QScrollBar::add-line, QScrollBar::sub-line { width: 0; height: 0; }
QScrollBar::add-page, QScrollBar::sub-page { background: transparent; }
"""

_VALUES = {
    "BG_DEEP": BG_DEEP, "SURFACE2": SURFACE2, "SURFACE": SURFACE, "LINE2": LINE2, "LINE": LINE, "BG": BG,
    "ORANGE_HI": ORANGE_HI, "ON_ORANGE": ON_ORANGE, "ORANGE": ORANGE, "INK": INK, "MUTED": MUTED,
    "DISABLED": DISABLED, "TRACK": TRACK,
}


def _fill(template: str) -> str:
    for name, value in _VALUES.items():  # längere Namen zuerst, damit %ORANGE% nicht %ORANGE_HI% zerlegt
        template = template.replace(f"%{name}%", value)
    return template


STYLE = _fill(_TEMPLATE)
