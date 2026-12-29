import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("CLAUDIOS_PLATFORM", "windows")  # die Tests nutzen die Windows-Sperrdatei, auch auf dem Mac

import gc  # noqa: E402
import sys  # noqa: E402

import pytest  # noqa: E402


@pytest.hookimpl(trylast=True)
def pytest_sessionfinish(session, exitstatus):
    """Qt sauber abbauen. In der CI (CI=true) und ohne laufende Abdeckungsmessung wird danach der Prozess direkt mit dem
    Testergebnis beendet: Der Abbau von Qt beim Beenden von Python stürzt auf manchen Linux-Rechnern ab (Exit-Code 139),
    obwohl alle Tests bestanden haben, und das würde jede CI rot färben."""
    try:
        from PySide6.QtWidgets import QApplication

        app = QApplication.instance()
        if app is not None:
            app.closeAllWindows()
            app.processEvents()
    except Exception:  # noqa: BLE001 – Aufräumen darf den Testlauf nie verändern
        pass
    gc.collect()
    # Der harte Exit folgt erst in pytest_unconfigure, damit pytest vorher die Zusammenfassung mit den Fehlernamen ausgibt.
    session.config._claudios_exitstatus = int(exitstatus)


def pytest_unconfigure(config):
    exitstatus = getattr(config, "_claudios_exitstatus", None)
    coverage_active = "coverage" in sys.modules and getattr(sys.modules["coverage"].Coverage, "current", lambda: None)() is not None
    if exitstatus is not None and os.environ.get("CI") == "true" and not coverage_active:
        sys.stdout.flush()
        sys.stderr.flush()
        os._exit(exitstatus)


@pytest.fixture(autouse=True)
def _no_revoke_at_google(monkeypatch):
    """Abmelden widerruft das Token im Hintergrund bei Google: in den Tests nie ins Netz."""
    from claudios.gsc import oauth

    monkeypatch.setattr(oauth, "revoke", lambda token, http=None, real=oauth.revoke: real(token, http) if http else True)
