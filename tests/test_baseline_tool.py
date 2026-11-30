"""Basislinie für die CI-Sicherheitsprüfung (tools/baseline.py)."""
import importlib.util
import json
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
spec = importlib.util.spec_from_file_location("baseline", ROOT / "tools" / "baseline.py")
baseline = importlib.util.module_from_spec(spec)
spec.loader.exec_module(baseline)

BANDIT = {"results": [{"test_id": "B603", "filename": "src\\claudios\\x.py", "line_number": 10},
                      {"test_id": "B603", "filename": "src/claudios/x.py", "line_number": 99}]}
PIP = {"dependencies": [{"name": "cryptography", "vulns": [{"id": "GHSA-1"}, {"id": "PYSEC-2"}]},
                        {"name": "httpx", "vulns": []}]}
NPM = {"vulnerabilities": {
    "minimist": {"severity": "critical", "via": [{"source": 1234, "title": "x"}]},
    "lodash": {"severity": "high", "via": ["minimist", {"source": 99}]},
    "tiny": {"severity": "low", "via": [{"source": 5}]},
    "transitive": {"severity": "high", "via": ["lodash"]},
}}


def write(tmp_path, name, data):
    path = tmp_path / name
    path.write_text(json.dumps(data), "utf-8")
    return path


def test_keys_are_stable_ignore_line_numbers_and_low_npm_severity():
    assert baseline.keys_for("bandit", BANDIT) == {"B603|src/claudios/x.py"}
    assert baseline.keys_for("pip-audit", PIP) == {"GHSA-1|cryptography", "PYSEC-2|cryptography"}
    assert baseline.keys_for("npm-audit", NPM) == {"minimist|1234", "lodash|99", "transitive|high"}  # ohne Quelle: Schweregrad


def test_export_then_check_passes_for_known_findings_and_fails_for_new_ones(tmp_path):
    raw = write(tmp_path, "raw.json", PIP)
    base = tmp_path / "baseline.json"
    assert baseline.check("pip-audit", raw, base) == 1          # ohne Basislinie: alles neu
    assert baseline.export("pip-audit", raw, base) == 0
    assert baseline.check("pip-audit", raw, base) == 0
    more = write(tmp_path, "more.json", {"dependencies": [{"name": "urllib3", "vulns": [{"id": "NEW-1"}]}]})
    assert baseline.check("pip-audit", more, base) == 1


def test_export_keeps_other_tools_and_is_sorted(tmp_path):
    base = tmp_path / "baseline.json"
    baseline.export("bandit", write(tmp_path, "b.json", BANDIT), base)
    baseline.export("npm-audit", write(tmp_path, "n.json", NPM), base)
    data = json.loads(base.read_text("utf-8"))
    assert data["tools"]["bandit"] == ["B603|src/claudios/x.py"]
    assert data["tools"]["npm-audit"] == sorted(data["tools"]["npm-audit"])
    assert baseline.check("bandit", write(tmp_path, "b2.json", BANDIT), base) == 0


def test_unreadable_output_is_never_a_pass(tmp_path):
    broken = tmp_path / "broken.json"
    broken.write_text("{not json", "utf-8")
    assert baseline.check("bandit", broken, tmp_path / "none.json") == 2
    assert baseline.check("bandit", tmp_path / "missing.json", tmp_path / "none.json") == 2


def test_unknown_tool_is_rejected(tmp_path):
    with pytest.raises(ValueError):
        baseline.keys_for("zap", {})


def test_committed_baseline_is_valid_and_security_workflow_uses_it():
    data = json.loads((ROOT / "tools" / "security-baseline.json").read_text("utf-8"))
    assert data["version"] == 1 and set(data["tools"]) == {"bandit", "pip-audit", "npm-audit"}
    workflow = (ROOT / ".github" / "workflows" / "security.yml").read_text("utf-8")
    assert workflow.count("tools/baseline.py check") == 4
