"""Installer und Workflows: Aktualisierungsdialog wie bei CLAUDIA, gepinnte Actions, Prüfsummen-Abbruch, Geheimnis-Prüfung."""
from __future__ import annotations

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
WORKFLOWS = sorted((ROOT / ".github" / "workflows").glob("*.yml"))
ISS = (ROOT / "installer" / "app.iss").read_text("utf-8") + (ROOT / "conejito_fw_setup" / "template.iss").read_text("utf-8")


def test_every_action_is_pinned_to_a_commit():
    uses = [line.strip() for wf in WORKFLOWS for line in wf.read_text("utf-8").splitlines() if "uses:" in line]
    assert uses and all(re.search(r"@[0-9a-f]{40}\b", line) for line in uses), uses


def test_installer_asks_before_update_repair_or_downgrade_but_never_when_silent():
    assert "AppId={{{#AppGuid}}" in ISS and "#define AppGuid \"6E1D2B34-7C59-4C0A-9F3A-2D5B8E41A7C9\"" in ISS  # gleiche AppId wie bisher
    assert "UninstKey = 'Software" in ISS and "{{#AppGuid}}_is1" in ISS  # der Deinstallations-Schlüssel gehört zur selben AppId
    for key in ("UpdateAsk", "SameAsk", "OlderAsk"):
        assert f"german.{key}=" in ISS and f"english.{key}=" in ISS
    code = ISS.split("InitializeSetup", 1)[1]
    assert code.index("WizardSilent") < code.index("MsgBox")  # stilles Update (im Programm) fragt nie nach
    assert "_internal" in ISS.split("[InstallDelete]", 1)[1].split("[", 1)[0]


def test_download_with_a_wrong_checksum_aborts_the_workflow_step():
    for name in ("zap-try.yml", "security.yml"):
        text = (ROOT / ".github" / "workflows" / name).read_text("utf-8")
        assert "sha256sum -c" in text and "exit 1" in text


def test_release_runs_tests_first_and_publishes_checksums_for_the_updater():
    text = (ROOT / ".github" / "workflows" / "build-windows.yml").read_text("utf-8")
    assert "needs: tests" in text and "SHA256SUMS.txt" in text and ".sha256" in text
    assert "draft" in text and "prerelease" in text and "concurrency:" in text


def test_secret_scan_covers_the_whole_history_with_a_pinned_tool():
    text = (ROOT / ".github" / "workflows" / "security.yml").read_text("utf-8")
    assert "fetch-depth: 0" in text and "gitleaks" in text and "sha256sum -c" in text
    assert (ROOT / ".gitleaks.toml").is_file()


def test_linux_test_jobs_install_the_qt_system_libraries_first():
    for name in ("ci.yml", "build-windows.yml"):
        text = (ROOT / ".github" / "workflows" / name).read_text("utf-8")
        assert "libegl1" in text and text.index("libegl1") < text.index("pytest -"), name


def test_release_builds_a_signed_mac_app_tests_it_and_publishes_it_with_a_checksum():
    text = (ROOT / ".github" / "workflows" / "build-windows.yml").read_text("utf-8")
    assert "runs-on: macos-latest" in text and "codesign --force --deep --sign -" in text
    assert "CLAUDIOS.app/Contents/MacOS/CLAUDIOS --selftest" in text and "_Mac.zip" in text
    assert "needs: [tests, mac]" in text and "download-artifact" in text
    assert "macos-latest" in (ROOT / ".github" / "workflows" / "ci.yml").read_text("utf-8")
