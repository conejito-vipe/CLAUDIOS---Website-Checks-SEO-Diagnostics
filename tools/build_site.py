"""Baut die Docs-Website aus dem Quellcode von CLAUDIOS.

Liest alle @check-Dekoratoren per AST (ohne Ausführung des Programms), schreibt site/assets/checks.json
und setzt Anzahl und Version in index.html und script.js. Bricht mit Exit 1 ab, wenn Pflichtfelder fehlen.

Aufruf (aus dem Repo-Wurzelverzeichnis):
  python3 tools/build_site.py --repo . --site docs
"""
from __future__ import annotations

import argparse
import ast
import datetime as dt
import hashlib
import json
import re
import sys
from pathlib import Path

FIELDS = ("title", "why", "method", "logic", "fix", "refs", "profiles", "kind", "source", "needs")
TEXT_FIELDS = ("title", "why", "method", "logic", "fix")
PROFILE_MAP = {"q": "quick", "s": "standard", "d": "deep"}
DEFAULTS = {"profiles": "qsd", "kind": "passive", "source": "local", "needs": ()}
CATEGORIES = {
    "ADS": ("Werbung (ads.txt)", "Advertising (ads.txt)"),
    "BRW": ("Browser", "Browser"),
    "CSS": ("CSS", "CSS"),
    "DNS": ("DNS", "DNS"),
    "EXP": ("Exponierte Dateien", "Exposed files"),
    "GSC": ("Google Search Console", "Google Search Console"),
    "HTM": ("HTML", "HTML"),
    "JSS": ("JavaScript", "JavaScript"),
    "LNK": ("Links", "Links"),
    "PRV": ("Datenschutz", "Privacy"),
    "SEC": ("Sicherheit", "Security"),
    "SEO": ("SEO", "SEO"),
    "SYS": ("System", "System"),
    "TKO": ("Subdomain-Übernahme", "Subdomain takeover"),
    "TLS": ("TLS und Zertifikate", "TLS and certificates"),
    "ZAP": ("ZAP-Analyse", "ZAP analysis"),
}
ID_RE = re.compile(r"^[A-Z]{3}-[A-Z]{3}-\d{3}$")


def module_constants(tree: ast.Module) -> dict:
    out = {}
    for node in tree.body:
        if isinstance(node, ast.Assign) and len(node.targets) == 1 and isinstance(node.targets[0], ast.Name):
            out[node.targets[0].id] = node.value
    return out


def evaluate(node: ast.AST, env: dict, depth: int = 0):
    if depth > 20:
        return ast.unparse(node)
    if isinstance(node, ast.Constant):
        return node.value
    if isinstance(node, (ast.List, ast.Tuple)):
        return [evaluate(e, env, depth + 1) for e in node.elts]
    if isinstance(node, ast.Dict):
        return {evaluate(k, env, depth + 1): evaluate(v, env, depth + 1) for k, v in zip(node.keys, node.values, strict=True)}
    if isinstance(node, ast.Name) and node.id in env:
        return evaluate(env[node.id], env, depth + 1)
    if isinstance(node, ast.BinOp) and isinstance(node.op, ast.Add):
        a, b = evaluate(node.left, env, depth + 1), evaluate(node.right, env, depth + 1)
        if isinstance(a, list) and isinstance(b, list):
            return a + b
        if isinstance(a, str) and isinstance(b, str):
            return a + b
    return ast.unparse(node)


def bilingual(text):
    if isinstance(text, str):
        parts = [p.strip() for p in text.split(" ## ")]
        return {"de": parts[0], "en": parts[1] if len(parts) > 1 else ""}
    if isinstance(text, dict):
        return {"de": text.get("de", ""), "en": text.get("en", "")}
    return {"de": "", "en": ""}


def extract(repo: Path) -> list[dict]:
    checks = []
    for path in sorted((repo / "src" / "claudios" / "checks").glob("*.py")):
        tree = ast.parse(path.read_text("utf-8"))
        env = module_constants(tree)
        for fn in [n for n in tree.body if isinstance(n, ast.FunctionDef)]:
            for dec in fn.decorator_list:
                if not (isinstance(dec, ast.Call) and getattr(dec.func, "id", "") == "check"):
                    continue
                cid = dec.args[0].value if dec.args and isinstance(dec.args[0], ast.Constant) else None
                entry = {"id": cid, "funktion": fn.name, "datei": f"src/claudios/checks/{path.name}"}
                for kw in dec.keywords:
                    if kw.arg in FIELDS:
                        entry[kw.arg] = evaluate(kw.value, env)
                for f in FIELDS:
                    if f not in entry:
                        entry[f] = DEFAULTS.get(f, [] if f == "refs" else "")
                for f in TEXT_FIELDS:
                    entry[f] = bilingual(entry[f])
                entry["refs"] = list(entry["refs"] or [])
                entry["profiles"] = [PROFILE_MAP[c] for c in (entry["profiles"] or "")]
                entry["needs"] = list(entry["needs"] or [])
                entry["kategorie"] = (cid or "").split("-")[0]
                checks.append(entry)
    checks.sort(key=lambda c: c["id"] or "")
    return checks


def validate(checks: list[dict]) -> list[str]:
    errors = []
    ids = [c["id"] for c in checks]
    if len(set(ids)) != len(ids):
        errors.append("doppelte IDs")
    for c in checks:
        cid = c["id"]
        if not cid or not ID_RE.match(cid):
            errors.append(f"{cid}: ungültige ID")
            continue
        for f in TEXT_FIELDS:
            for lang in ("de", "en"):
                if not c[f][lang].strip():
                    errors.append(f"{cid}: {f}.{lang} fehlt")
        if not c["refs"] or any(not str(r).startswith("https://") for r in c["refs"]):
            errors.append(f"{cid}: Quellen fehlen oder sind nicht https")
        if c["kategorie"] not in CATEGORIES:
            errors.append(f"{cid}: unbekannte Kategorie")
    return errors


def sha(entry: dict) -> str:
    return hashlib.sha256(json.dumps(entry, ensure_ascii=False, sort_keys=True).encode("utf-8")).hexdigest()[:16]


def patch_text(path: Path, pattern: str, replacement: str) -> bool:
    with path.open(encoding="utf-8", newline="") as handle:  # newline="": die Zeilenenden der Datei bleiben, wie sie sind
        text = handle.read()
    new = re.sub(pattern, replacement, text)
    if new != text:
        path.write_text(new, "utf-8", newline="")
        return True
    return False


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--repo", default=".")
    ap.add_argument("--site", default="docs")
    args = ap.parse_args()
    repo, site = Path(args.repo).resolve(), Path(args.site).resolve()

    checks = extract(repo)
    errors = validate(checks)
    if errors:
        print("Abbruch, Pflichtfelder fehlen:")
        for e in errors:
            print("  -", e)
        return 1
    for c in checks:
        c["hash"] = sha({k: v for k, v in c.items()})
    version = re.search(r'__version__ = "([^"]+)"', (repo / "src" / "claudios" / "__init__.py").read_text("utf-8")).group(1)
    used = sorted({c["kategorie"] for c in checks})
    data = {
        "stand": dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%d"),
        "version": version,
        "anzahl": len(checks),
        "kategorien": {k: {"de": CATEGORIES[k][0], "en": CATEGORIES[k][1]} for k in used},
        "pruefungen": checks,
    }
    assets = site / "assets"
    assets.mkdir(parents=True, exist_ok=True)
    (assets / "checks.json").write_text(json.dumps(data, ensure_ascii=False, indent=1) + "\n", "utf-8")

    n = str(len(checks))
    changed = []
    for name in ("index.html", "assets/script.js"):
        p = site / name
        if patch_text(p, r"(?<![\d.])118(?![\d.])", n):
            changed.append(name)
    if patch_text(site / "index.html", r"Version \d+\.\d+\.\d+", f"Version {version}"):
        changed.append("index.html (Version)")
    print(f"{len(checks)} Prüfungen, Version {version}, Stand {data['stand']}; geändert: {', '.join(changed) or 'nichts'}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
