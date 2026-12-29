"""Nur Test: alter und neuer Stand der Browser-Skripte gegen einen lokalen Dienst (Firefox, WebKit, Chromium über ZAP)."""
import concurrent.futures as cf, itertools, json, os, re, secrets, shutil, socket, subprocess, sys, time, urllib.request
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent; W = Path(sys.argv[1]).resolve(); JAR = sys.argv[2]
NODE, JAVA = shutil.which("node"), shutil.which("java")
NPM = ROOT / "src/claudios/components/npm"; NAMES = "target.example.test intern.example.test"
hosts = Path(r"C:\Windows\System32\drivers\etc\hosts") if os.name == "nt" else Path("/etc/hosts")
if os.name == "nt": hosts.write_text(hosts.read_text() + f"\n127.0.0.1 {NAMES}\n")
else: subprocess.run(["sudo", "tee", "-a", str(hosts)], input=f"\n127.0.0.1 {NAMES}\n", text=True, stdout=subprocess.DEVNULL, check=True)
os.chdir(W)
subprocess.run(["openssl", "req", "-x509", "-newkey", "rsa:2048", "-nodes", "-keyout", "k.pem", "-out", "c.pem", "-days", "2", "-subj", "//CN=target.example.test" if os.name == "nt" else "/CN=target.example.test",
                "-addext", "subjectAltName=DNS:*.example.test,IP:127.0.0.1"], check=True, stderr=subprocess.DEVNULL)
shutil.copy(ROOT / "livetest/srv.js", "srv.js")
def script(kind, stand, engine=None, real=False):
    name = f"{kind}_probe.js"
    text = (NPM / name).read_text("utf-8") if stand == "neu" else subprocess.run(["git", "show", f"67a8e80:src/claudios/components/npm/{name}"], cwd=ROOT, capture_output=True, check=True).stdout.decode("utf-8")
    if engine: text, n = re.subn(r"const ENGINES = .*", f'const ENGINES = [["{engine}", {engine}]];', text); assert n == 1
    if not real and kind == "engine": text = text.replace("browser.newContext({", "browser.newContext({ ignoreHTTPSErrors: true,"); assert "ignoreHTTPSErrors" in text
    p = W / f"{kind}_{stand}_{engine}_{real}.js"; p.write_text(text, "utf-8"); return p
# ZAP wie im Programm starten
from claudios.core.probe_zap import command
key = secrets.token_hex(16); zport = 8090
def api(path):
    return urllib.request.build_opener(urllib.request.ProxyHandler({})).open(urllib.request.Request(f"http://127.0.0.1:{zport}{path}", headers={"X-ZAP-API-KEY": key}), timeout=15).read()
zap = subprocess.Popen(command(JAVA, JAR, W / "zaphome", zport, key), stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
for _ in range(120):
    try: print("ZAP", api("/JSON/core/view/version/").decode()); break
    except OSError: time.sleep(1)
(W / "root.pem").write_bytes(api("/OTHER/core/other/rootcert/"))
port = itertools.count(20000, 10); bad = []
def probe(path, payload, tag):
    i, o = W / f"in_{tag}.json", W / f"out_{tag}.json"; i.write_text(json.dumps(payload))
    r = subprocess.run([NODE, path, i, o], capture_output=True, text=True, timeout=150)
    if not o.exists(): return {"error": r.stderr[-300:], "pages": []}
    d = json.loads(o.read_text("utf-8")); return d["engines"][0] if "engines" in d else d
def base(host, ip, url): return {"urls": [url], "host": host, "registrable": host.split(".", 1)[-1] if host.startswith("target") else host, "ip": ip, "ua_suffix": "livetest", "proxy_port": zport, "cert_path": str(W / "root.pem")}
def case(engine, stand, mode, T):
    tag = f"{engine}_{stand}_{mode}"; log = W / f"log_{tag}"; log.write_text("")
    srv = subprocess.Popen([NODE, "srv.js", mode, str(T), str(log)])
    try:
        time.sleep(1); kind = "zap" if engine == "zap" else "engine"
        d = probe(script(kind, stand, None if kind == "zap" else engine), base("target.example.test", "127.0.0.1", f"https://target.example.test:{T}/"), tag)
    finally: srv.kill()
    pg = (d["pages"] or [{}])[0]; hits = log.read_text().split("\n")[:-1]
    ok = not hits and (pg.get("status") == 200 or mode.startswith("nav"))
    return f"{engine:8}{stand:4} {mode:10} status={pg.get('status')} Treffer={hits} {'' if ok else (d.get('error') or pg.get('error') or '')}", stand == "neu" and not ok, tag
with cf.ThreadPoolExecutor(3) as ex:
    jobs = [ex.submit(case, e, s, m, next(port)) for e in ("firefox", "webkit", "zap") for s in ("alt", "neu") for m in ("direct", "redir", "name", "ws", "nav", "navdirect")]
    for j in jobs:
        try: line, fail, tag = j.result()
        except Exception as exc: line, fail, tag = f"FEHLER {exc!r}"[:300], True, "?"
        print(line, flush=True); bad += [tag] if fail else []
ip = socket.gethostbyname("example.com")
for e in ("firefox", "webkit", "zap"):  # echte Seite, unveränderte Skripte
    k = "zap" if e == "zap" else "engine"; d = probe(script(k, "neu", None if k == "zap" else e, True), base("example.com", ip, "https://example.com/"), "echt_" + e)
    pg = (d["pages"] or [{}])[0]; print("echt example.com", e, d.get("version") or d.get("browser"), pg.get("status"), pg.get("error"), d.get("error")); bad += [] if pg.get("status") == 200 and not pg.get("error") else ["echt_" + e]
time.sleep(5); al = json.loads(api("/JSON/core/view/alerts/?start=0&count=500"))["alerts"]
print("ZAP-Funde für example.com:", sorted({a["alert"] for a in al if "example.com" in a["url"]})[:6])
from claudios.gsc import oauth
import httpx
with httpx.Client(timeout=15, trust_env=False) as c: r = c.post(oauth.REVOKE_URL, data={"token": "claudios-test-not-a-token"})
print("Google-Widerruf mit Platzhalter:", r.status_code, r.text.split(), "revoke() =", oauth.revoke("claudios-test-not-a-token"))
zap.kill(); print("FEHLGESCHLAGEN:" if bad else "ALLES OK", bad); sys.exit(bool(bad))
