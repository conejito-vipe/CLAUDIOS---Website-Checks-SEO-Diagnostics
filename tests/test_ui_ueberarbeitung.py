"""Oberfläche: Seitenleiste mittig und nicht angeschnitten, Fenster zeigt alle Einträge, neue Fußzeile, Hilfe mit Schließen-Kreuz,
Experteneinstellungen im eigenen Fenster."""
from pathlib import Path

import pytest

pytest.importorskip("PySide6")

ROOT = Path(__file__).resolve().parent.parent


@pytest.fixture(scope="module")
def qapp():
    from PySide6.QtWidgets import QApplication

    return QApplication.instance() or QApplication([])


@pytest.fixture
def window(qapp, tmp_path, monkeypatch):
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path))
    from claudios.i18n.strings import get_lang, set_lang
    from claudios.ui.main_window import MainWindow

    old = get_lang()
    set_lang("de")
    win = MainWindow({"language": "de", "allow_localhost": False})
    yield win
    win.close()
    set_lang(old)


def test_the_rail_row_is_tall_enough_for_icon_gap_and_label(qapp):
    from PySide6.QtGui import QFontMetrics

    from claudios.ui import rail

    font = rail.label_font()
    content = rail.SIZE + rail.GAP + QFontMetrics(font).height()
    assert rail.row_height() == content + 2 * rail.PAD  # Inhalt mittig, oben und unten gleicher Rand
    assert rail.RailDelegate().sizeHint(None, None).height() == rail.row_height()


def test_icon_and_label_sit_centered_in_the_row_and_nothing_is_cut_off(qapp):
    from PySide6.QtCore import QRect
    from PySide6.QtGui import QColor, QImage, QPainter, QStandardItem, QStandardItemModel
    from PySide6.QtWidgets import QStyle, QStyleOptionViewItem

    from claudios.ui import rail
    from claudios.ui.navicons import nav_icon

    model = QStandardItemModel()
    item = QStandardItem("Ergebnisse gÄg")
    item.setIcon(nav_icon("nav.results"))
    model.appendRow(item)
    height = rail.row_height()
    image = QImage(108, height + 40, QImage.Format.Format_ARGB32)
    image.fill(QColor("#000000"))
    option = QStyleOptionViewItem()
    option.rect = QRect(0, 20, 108, height)
    option.state = QStyle.StateFlag.State_Enabled
    painter = QPainter(image)
    delegate = rail.RailDelegate(muted="#FFFFFF")
    delegate.paint(painter, option, model.index(0, 0))
    painter.end()
    rows = [y for y in range(image.height()) if any(image.pixelColor(x, y).red() > 60 for x in range(image.width()))]
    assert rows, "nichts gezeichnet"
    top_gap, bottom_gap = rows[0] - 20, (20 + height - 1) - rows[-1]
    assert top_gap >= 0 and bottom_gap >= 0 and rows[0] >= 20 and rows[-1] <= 20 + height - 1  # nichts über oder unter der Zeile
    assert abs(top_gap - bottom_gap) <= rail.PAD  # Inhalt sitzt mittig (Schriftabstände erlauben einen kleinen Unterschied)


def test_the_window_is_tall_enough_to_show_every_rail_entry(window):
    from claudios.ui import rail

    visible = sum(1 for i in range(window.nav.count()) if not window.nav.item(i).isHidden())
    assert window.nav.height() >= visible * rail.row_height(window.nav.font())  # Rahmen je nach Stil, nie weniger als die Zeilen
    assert window.height() >= window.minimumHeight() >= 520
    assert window.nav.item(window.nav_keys.index("nav.about")).isHidden() is False  # „Info“ ist eingeblendet


def test_the_footer_has_the_wording_of_the_framework(window):
    window.retranslate()
    footer = window.footer
    assert footer.before.text() == "vibecoded for humans not systems by"
    assert footer.author.text() == "conejito-vipe"
    assert footer.tail.text() == "with Claude (Anthropic)"
    assert footer.after.text().startswith("· ") and footer.after.text().endswith("Zeilen Python-Code")


def test_the_help_close_cross_leads_back_to_the_previous_page(window):
    window.nav.setCurrentRow(window.nav_keys.index("nav.components"))
    window.show_help()
    assert window.stack.currentIndex() == window.nav_keys.index("nav.help")
    window.help.close_btn.click()
    assert window.stack.currentIndex() == window.nav_keys.index("nav.components")
    window.show_help()
    window.show_help()  # zweimal Hilfe: das Kreuz führt trotzdem zur Seite davor
    window.help.close_btn.click()
    assert window.stack.currentIndex() == window.nav_keys.index("nav.components")


def test_the_expert_settings_open_in_their_own_window_with_a_close_button(qapp, monkeypatch):
    from claudios.ui import expert_box

    box = expert_box.ExpertBox()
    box.retranslate()
    assert not box.dialog.isVisible()
    box.toggle.click()
    assert box.dialog.isVisible() and box.body.parent() is box.dialog  # die Schalter stehen im eigenen Fenster
    assert box.close_btn.text() == "Schließen"
    box.close_btn.click()
    assert not box.dialog.isVisible()


def test_the_expert_window_closes_before_the_services_page_opens(qapp):
    from claudios.ui import expert_box

    opened = []
    box = expert_box.ExpertBox(lambda: opened.append(box.dialog.isVisible()))
    box.retranslate()
    box.toggle.click()
    box.keys_btn.click()
    assert opened == [False] and not box.dialog.isVisible()


def test_the_rail_module_equals_the_framework_copy():
    copy = ROOT / "conejito_fw" / "ui_qt" / "rail.py"
    if not copy.exists():
        pytest.skip("kein Framework-Ordner in dieser Umgebung")
    assert (ROOT / "src" / "claudios" / "ui" / "rail.py").read_text("utf-8") == copy.read_text("utf-8")


def _fw(rel):
    from pathlib import Path
    return Path(__file__).resolve().parents[1] / "conejito_fw" / rel


def test_dashboard_adapter_und_seite(tmp_path, monkeypatch):
    from datetime import UTC, datetime

    from claudios.core import dashboard
    from claudios.report import history

    monkeypatch.setattr(history, "history_dir", lambda: tmp_path)
    for day, sev in ((1, 4), (2, 2)):
        rec = {"version": 1, "saved": datetime(2026, 1, day, tzinfo=UTC).isoformat(), "host": "a.de", "score": 50 + day,
               "findings": [{"check_id": "x", "severity": sev, "msg_de": "de", "msg_en": "en", "count": 1}]}
        (tmp_path / f"a.de_2026010{day}.json").write_text(__import__("json").dumps(rec), "utf-8")
    dash = dashboard.build(history.all_runs("en"), now=datetime(2026, 1, 3, tzinfo=UTC).timestamp())
    site = dash["sites"][0]
    assert site["runs"] == 2 and site["fixed"] == 1 and site["counts"]["warn"] == 1 and site["findings"][0]["title"] == "en"
    assert history.delete_host("a.de") == 2 and history.all_runs() == []


def test_dashboard_kopien_gleich_framework():
    import pytest
    pairs = (("dashboard/__init__.py", "src/claudios/core/dashboard.py"), ("ui_qt/dashboard.py", "src/claudios/ui/dashboard_view.py"))
    from pathlib import Path
    root = Path(__file__).resolve().parents[1]
    for fw, mine in pairs:
        if not _fw(fw).exists():
            pytest.skip("Framework nicht im Repo")
        assert _fw(fw).read_text("utf-8") == (root / mine).read_text("utf-8")
