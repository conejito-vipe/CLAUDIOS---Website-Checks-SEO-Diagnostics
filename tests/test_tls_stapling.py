"""OCSP-Stapling (TLS-OCS-001) und eingebettete SCT (TLS-SCT-001) aus dem sslyze-Lauf."""
import pytest

from claudios.checks import sslchecks
from claudios.checks._util import CheckSkipped
from claudios.core.findings import Severity as S
from claudios.core.guard import normalize_input
from claudios.core.snapshot import Snapshot


def snap():
    return Snapshot(target=normalize_input("example.com"), level=1, profile="standard")


def scan(**dep):
    base = {"leaf_certificate_has_must_staple_extension": False, "leaf_certificate_signed_certificate_timestamps_count": 3,
            "ocsp_response": {"response_status": "SUCCESSFUL"}, "ocsp_response_is_trusted": True}
    base.update(dep)
    return {"certificate_info": {"status": "COMPLETED", "result": {"certificate_deployments": [base]}}}


@pytest.fixture
def fake(monkeypatch):
    calls = []

    def install(result):
        def _scan(snap_, options):
            calls.append(options)
            return result
        monkeypatch.setattr(sslchecks, "_scan", _scan)
        return calls
    return install


def test_stapled_trusted_response_has_no_finding(fake):
    fake(scan())
    assert sslchecks.ocsp_stapling(snap()) == []


def test_missing_stapling_is_a_note_and_must_staple_without_it_a_warning(fake):
    fake(scan(ocsp_response=None))
    found = sslchecks.ocsp_stapling(snap())
    assert [(f.check_id, f.severity) for f in found] == [("TLS-OCS-001", S.NOTE)]
    fake(scan(ocsp_response=None, leaf_certificate_has_must_staple_extension=True))
    assert [f.severity for f in sslchecks.ocsp_stapling(snap())] == [S.WARNING]


def test_faulty_or_untrusted_stapled_response_is_a_warning(fake):
    fake(scan(ocsp_response={"response_status": "TRY_LATER"}))
    assert [f.severity for f in sslchecks.ocsp_stapling(snap())] == [S.WARNING]
    fake(scan(ocsp_response_is_trusted=False))
    assert [f.severity for f in sslchecks.ocsp_stapling(snap())] == [S.WARNING]


def test_sct_counts(fake):
    fake(scan())
    assert sslchecks.ct_scts(snap()) == []
    fake(scan(leaf_certificate_signed_certificate_timestamps_count=0))
    assert [(f.check_id, f.severity) for f in sslchecks.ct_scts(snap())] == [("TLS-SCT-001", S.NOTE)]
    fake(scan(leaf_certificate_signed_certificate_timestamps_count=None))
    with pytest.raises(CheckSkipped):
        sslchecks.ct_scts(snap())


def test_one_sslyze_run_serves_protocols_stapling_and_sct(fake, monkeypatch):
    calls = fake(scan())
    s = snap()
    sslchecks.ocsp_stapling(s)
    sslchecks.ct_scts(s)
    assert len(calls) == 1 and calls[0] == sslchecks.PASSIVE_OPTIONS
