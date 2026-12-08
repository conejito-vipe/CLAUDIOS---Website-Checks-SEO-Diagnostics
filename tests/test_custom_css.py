"""Programmfarben aus ui/custom.css (statt fester Werte im Code): alle Einträge vorhanden, Rückfall bei fehlender Datei, Werte unverändert."""
from claudios.ui import theme


def test_all_colors_come_from_custom_css():
    text = open(theme.CUSTOM_CSS, encoding="utf-8").read()
    for key in theme._FALLBACK:
        assert "--%s:" % key in text, key
    assert theme.load_custom() == {k: v.upper() for k, v in theme._FALLBACK.items()}   # heutige Farben gehen nicht verloren


def test_missing_file_uses_fallback(tmp_path):
    assert theme.load_custom(str(tmp_path / "fehlt.css")) == theme._FALLBACK


def test_custom_value_wins_and_comments_ignored(tmp_path):
    p = tmp_path / "c.css"
    p.write_text(":root { /* --orange: #000000; */ --orange: #123ABC; --unbekannt: #FFFFFF; }", "utf-8")
    c = theme.load_custom(str(p))
    assert c["orange"] == "#123ABC" and "unbekannt" not in c and c["bg"] == theme._FALLBACK["bg"]
