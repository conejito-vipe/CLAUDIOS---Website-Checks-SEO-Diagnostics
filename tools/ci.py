#!/usr/bin/env python3
"""Bau-Befehle für das Release, aufgerufen vom Framework-Workflow (.github/workflows/release.yml).

  python tools/ci.py package dist          Quellpaket (ZIP), RELEASE_NOTES.md im Projektordner
  python tools/ci.py exe dist-exe          Windows-Programm (onedir) und portables ZIP (nur Windows)
  python tools/ci.py installer             Windows-Installer (Inno Setup, nur Windows)
  python tools/ci.py mac                   CLAUDIOS.app (nur macOS; ZIP und Prüfsumme legt die Vorlage an)
"""
from __future__ import annotations

import os
import re
import shutil
import subprocess
import sys
import zipfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
APP = "CLAUDIOS"
PY = sys.executable
BUILD_LOCK = os.path.join(ROOT, "tools", "requirements", "build.txt")
LICENSE_FILES = ["LICENSE", "LICENSE.de.txt", "THIRD_PARTY_NOTICES.md", "THIRD_PARTY_NOTICES.de.md"]
COLLECT_SUBMODULES = ["httpx", "httpcore", "h2", "hpack", "hyperframe", "dns", "anyio", "h11", "idna", "sniffio", "certifi"]
COPY_METADATA = ["httpx", "httpcore", "h2", "dnspython"]


def version() -> str:
    with open(os.path.join(ROOT, "src", "claudios", "__init__.py"), encoding="utf-8") as fh:
        m = re.search(r'__version__\s*=\s*"([^"]+)"', fh.read())
    if not m:
        raise SystemExit("Keine Version in src/claudios/__init__.py gefunden.")
    return m.group(1)


def section(path: str, v: str) -> str:
    """Abschnitt '## <Version>' aus einer Changelog-Datei (ohne Überschrift)."""
    with open(os.path.join(ROOT, path), encoding="utf-8") as fh:
        lines = fh.read().splitlines()
    out, on = [], False
    for ln in lines:
        if ln.startswith("## "):
            if on:
                break
            on = bool(re.match(r"## %s\b" % re.escape(v), ln))
            continue
        if on:
            out.append(ln)
    if not out:
        raise SystemExit("Kein Abschnitt %s in %s." % (v, path))
    return "\n".join(out).strip()


def release_notes(v: str) -> str:
    """RELEASE_NOTES.md: Englisch, Deutsch eingeklappt (wie die Pull Requests)."""
    en = section("CHANGELOG.md", v)
    de = section("CHANGELOG.de.md", v)
    text = "# %s %s\n\n%s\n\n<details>\n<summary>Deutsch</summary>\n\n%s\n\n</details>\n" % (APP, v, en, de)
    with open(os.path.join(ROOT, "RELEASE_NOTES.md"), "w", encoding="utf-8", newline="\n") as fh:
        fh.write(text)
    return text


def package(folder: str) -> None:
    v = version()
    release_notes(v)
    target = os.path.join(ROOT, folder)
    os.makedirs(target, exist_ok=True)
    zip_path = os.path.join(target, "%s_v%s.zip" % (APP, v))
    subprocess.run(["git", "archive", "--format=zip", "-o", zip_path, "HEAD"], cwd=ROOT, check=True)
    print("Paket:", zip_path)


def install_locked() -> None:
    """Ersetzt die frei aufgelösten Pakete durch die gesperrten Versionen mit Prüfsumme: nur diese kommen ins Programm."""
    subprocess.run([PY, "-m", "pip", "install", "--require-hashes", "--only-binary=:all:", "-r", BUILD_LOCK], cwd=ROOT, check=True)


def pyinstaller(name: str, extra: list[str], out: str) -> None:
    opts = ["--noconfirm", "--name", name,
            "--distpath", os.path.join(out, "dist"),
            "--workpath", os.path.join(out, "build"),
            "--specpath", out,
            "--paths", ROOT, "--paths", os.path.join(ROOT, "src"), "--collect-submodules", "claudios", "--collect-data", "claudios"]
    for pkg in COLLECT_SUBMODULES:
        opts += ["--collect-submodules", pkg]
    for pkg in COPY_METADATA:
        opts += ["--copy-metadata", pkg]
    # PyInstaller löst relative Pfade am Spec-Ordner auf: deshalb absolute Pfade.
    opts += ["--collect-data", "certifi", "--hidden-import", "dns.query",
             "--add-data", "%s%sclaudios/assets" % (os.path.join(ROOT, "assets"), os.pathsep)]
    opts += extra + [os.path.join(ROOT, "installer", "launcher.py")]
    install_locked()
    # Zeilenzahl für die Fußzeile: im Build gibt es keine .py-Dateien mehr, dort liest buildinfo.python_lines() build_info.json
    subprocess.run([PY, os.path.join(ROOT, "tools", "count_loc.py")], cwd=ROOT, check=True)
    subprocess.run([PY, "-m", "PyInstaller", *opts], cwd=ROOT, check=True)


def exe(folder: str) -> None:
    v = version()
    out = os.path.join(ROOT, folder, "_work")
    icon = os.path.join(ROOT, "installer", "art", "app.ico")
    extra = ["--onedir", "--windowed"] + (["--icon", icon] if os.path.exists(icon) else [])
    pyinstaller(APP, extra, out)
    prog = os.path.join(out, "dist", APP)
    for f in LICENSE_FILES:
        shutil.copy(os.path.join(ROOT, f), prog)
    zip_path = os.path.join(ROOT, folder, "%s_v%s_Windows.zip" % (APP, v))
    with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED) as zf:
        for base, _, files in os.walk(prog):
            for name in files:
                full = os.path.join(base, name)
                zf.write(full, os.path.join(APP, os.path.relpath(full, prog)))
    print("Programm:", prog, "| ZIP:", zip_path)


def mac() -> None:
    out = os.path.join(ROOT, "dist-exe", "_work")
    icon = os.path.join(ROOT, "installer", "art", "app.icns")
    extra = ["--windowed", "--osx-bundle-identifier", "de.conejito.claudios"] + (["--icon", icon] if os.path.exists(icon) else [])
    pyinstaller(APP, extra, out)
    for f in LICENSE_FILES:
        shutil.copy(os.path.join(ROOT, f), os.path.join(out, "dist", APP + ".app", "Contents", "MacOS"))


def installer() -> None:
    v = version()
    iscc = os.path.join(os.environ.get("ProgramFiles(x86)", r"C:\Program Files (x86)"), "Inno Setup 6", "ISCC.exe")
    subprocess.run([iscc, "/DAppVersion=%s" % v, os.path.join("installer", "app.iss")], cwd=ROOT, check=True)


def main(argv: list[str]) -> int:
    cmd = argv[1] if len(argv) > 1 else ""
    if cmd == "package":
        package(argv[2] if len(argv) > 2 else "dist")
    elif cmd == "exe":
        exe(argv[2] if len(argv) > 2 else "dist-exe")
    elif cmd == "installer":
        installer()
    elif cmd == "mac":
        mac()
    else:
        print(__doc__)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
