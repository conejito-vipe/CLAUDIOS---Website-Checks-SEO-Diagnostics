"""Basislinie für die Sicherheitsprüfung in CI: bekannte, bewusst akzeptierte Funde werden in einer JSON-Datei
festgehalten. CI schlägt nur bei Funden fehl, die dort nicht stehen.

Aufruf:
  python tools/baseline.py export <bandit|pip-audit|npm-audit> <rohdaten.json> <basislinie.json>
  python tools/baseline.py check  <bandit|pip-audit|npm-audit> <rohdaten.json> <basislinie.json>

export: fügt alle aktuellen Funde zur Basislinie hinzu (bewusste Entscheidung, Änderung im Repo sichtbar).
check:  Exit 0, wenn alle Funde bekannt sind; Exit 1 und Liste der neuen Funde sonst. Fehlende oder unlesbare
        Rohdaten ergeben Exit 2 (nie stillschweigend bestanden).
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

SEVERE = ("high", "critical")
TOOLS = ("bandit", "pip-audit", "npm-audit")


def keys_for(tool: str, raw: dict) -> set[str]:
    """Stabile Schlüssel je Fund; Zeilennummern bleiben draußen, weil sie sich bei jeder Änderung verschieben."""
    keys: set[str] = set()
    if tool == "bandit":
        for item in raw.get("results") or []:
            keys.add(f"{item.get('test_id')}|{str(item.get('filename', '')).replace(chr(92), '/')}")
    elif tool == "pip-audit":
        for dep in raw.get("dependencies") or []:
            for vuln in dep.get("vulns") or []:
                keys.add(f"{vuln.get('id')}|{dep.get('name')}")
    elif tool == "npm-audit":
        for name, entry in (raw.get("vulnerabilities") or {}).items():
            if not isinstance(entry, dict) or entry.get("severity") not in SEVERE:
                continue
            advisories = [v.get("source") for v in entry.get("via") or [] if isinstance(v, dict)]
            for source in advisories or [entry.get("severity")]:
                keys.add(f"{name}|{source}")
    else:
        raise ValueError(f"unbekanntes Werkzeug: {tool}")
    return {key for key in keys if "None" not in key}


def load(path: Path) -> dict:
    return json.loads(path.read_text("utf-8"))


def baseline_keys(path: Path, tool: str) -> set[str]:
    if not path.is_file():
        return set()
    return set(load(path).get("tools", {}).get(tool, []))


def export(tool: str, raw_path: Path, baseline_path: Path) -> int:
    found = keys_for(tool, load(raw_path))
    data = load(baseline_path) if baseline_path.is_file() else {"version": 1, "tools": {}}
    data.setdefault("tools", {})[tool] = sorted(set(data["tools"].get(tool, [])) | found)
    baseline_path.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", "utf-8")
    print(f"{tool}: {len(found)} Funde in der Basislinie, insgesamt {len(data['tools'][tool])}")
    return 0


def check(tool: str, raw_path: Path, baseline_path: Path) -> int:
    try:
        found = keys_for(tool, load(raw_path))
    except (OSError, ValueError, AttributeError):
        print(f"{tool}: Rohdaten nicht lesbar, Prüfung gilt als nicht ausgeführt")
        return 2
    new = sorted(found - baseline_keys(baseline_path, tool))
    if not new:
        print(f"{tool}: {len(found)} Funde, alle bekannt")
        return 0
    print(f"{tool}: {len(new)} neue Funde (nicht in der Basislinie):")
    for key in new[:50]:
        print(f"  - {key}")
    return 1


if __name__ == "__main__":
    if len(sys.argv) != 5:
        print(__doc__)
        sys.exit(2)
    action, tool, raw, base = sys.argv[1], sys.argv[2], Path(sys.argv[3]), Path(sys.argv[4])
    if action not in ("export", "check") or tool not in TOOLS:
        print(__doc__)
        sys.exit(2)
    sys.exit((export if action == "export" else check)(tool, raw, base))
