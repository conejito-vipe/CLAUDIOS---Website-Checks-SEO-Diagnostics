"""Deinstallation: auf dem Mac wird der ganze Datenordner entfernt, unter Windows bleibt er dem Deinstaller überlassen."""
from claudios.ui import uninstall


def test_mac_removes_the_whole_data_folder(tmp_path):
    folder = tmp_path / "CLAUDIOS"
    (folder / "tools" / "x").mkdir(parents=True)
    (folder / "tools" / "x" / "datei").write_text("x", "utf-8")
    assert uninstall.remove_app_data(folder, "darwin") is True
    assert not folder.exists()


def test_mac_missing_folder_is_fine(tmp_path):
    assert uninstall.remove_app_data(tmp_path / "gibt-es-nicht", "darwin") is True


def test_windows_leaves_the_folder_to_the_uninstaller(tmp_path):
    folder = tmp_path / "CLAUDIOS"
    folder.mkdir()
    assert uninstall.remove_app_data(folder, "win32") is True
    assert folder.exists()


def test_failure_is_reported_not_hidden(tmp_path, monkeypatch):
    folder = tmp_path / "CLAUDIOS"
    folder.mkdir()

    def boom(_):
        raise PermissionError("gesperrt")
    monkeypatch.setattr(uninstall.shutil, "rmtree", boom)
    assert uninstall.remove_app_data(folder, "darwin") is False
