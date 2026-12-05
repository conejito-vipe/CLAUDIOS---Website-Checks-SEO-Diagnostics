"""Deinstallation: auf dem Mac wird der ganze Datenordner entfernt, unter Windows bleibt er dem Deinstaller überlassen."""
from types import SimpleNamespace

from claudios import paths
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


def test_mac_keep_leaves_only_the_config_folder(tmp_path):
    folder = tmp_path / "CLAUDIOS"
    keep = folder / "config"
    keep.mkdir(parents=True)
    (keep / "history.json").write_text("{}", "utf-8")
    (folder / "tools").mkdir()
    (folder / "tools" / "datei").write_text("x", "utf-8")
    assert uninstall.remove_app_data(folder, "darwin", frozenset({keep})) is True
    assert not (folder / "tools").exists()
    assert (keep / "history.json").exists()


def test_perform_removal_keep_data_skips_settings(monkeypatch):
    calls: dict = {}

    def fake_uninstall(keys):
        calls["keys"] = list(keys)
        return {}

    def fake_remove(folder, platform, keep=None):
        calls["keep"] = keep
        return True

    monkeypatch.setattr(uninstall.manager, "uninstall_items",
                        lambda: [SimpleNamespace(key=k) for k in ["tools", "config", "reports", "cache"]])
    monkeypatch.setattr(uninstall.manager, "uninstall", fake_uninstall)
    monkeypatch.setattr(uninstall.history, "delete_all", lambda: calls.__setitem__("history", True))
    monkeypatch.setattr(uninstall.apikeys, "KNOWN", ["svc"])
    monkeypatch.setattr(uninstall.apikeys, "delete", lambda s: calls.__setitem__("apikey", s))
    monkeypatch.setattr(uninstall, "remove_app_data", fake_remove)
    assert uninstall.perform_removal(keep_data=True) == []
    assert calls["keys"] == ["tools", "cache"]
    assert "history" not in calls and "apikey" not in calls
    assert paths.config_dir() in calls["keep"]
    assert uninstall.audit_log_path() in calls["keep"]


def test_audit_log_survives_every_mac_uninstall(tmp_path):
    folder = tmp_path / "CLAUDIOS"
    logs = folder / "logs"
    logs.mkdir(parents=True)
    (logs / "audit.jsonl").write_text("{}", "utf-8")
    (logs / "claudios.log").write_text("x", "utf-8")
    keep = frozenset({logs / "audit.jsonl"})
    assert uninstall.remove_app_data(folder, "darwin", keep) is True
    assert (logs / "audit.jsonl").read_text("utf-8") == "{}"
    assert not (logs / "claudios.log").exists()
