"""Schutz der Browser-Skripte vor lokalen und privaten Zielen: Namen, Adressen, DNS-Auflösung; in allen vier Skripten identisch."""
from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path

import pytest

NPM = Path(__file__).resolve().parent.parent / "src" / "claudios" / "components" / "npm"
SCRIPTS = ("browser_probe.js", "engine_probe.js", "shot_probe.js", "zap_probe.js")
NODE = shutil.which("node")


def block(name: str) -> str:
    text = (NPM / name).read_text("utf-8").replace("\r\n", "\n")
    start = text.index("// BEGIN-NETGUARD")
    return text[start:text.index("// END-NETGUARD") + len("// END-NETGUARD")]


def test_the_guard_is_identical_in_all_browser_scripts_and_used_for_every_request():
    assert len({block(n) for n in SCRIPTS}) == 1
    for name in SCRIPTS:
        text = (NPM / name).read_text("utf-8")
        assert 'await blockedHost(host)' in text and "isLocalName(host))" not in text, name


def run_node(code: str, workdir: Path) -> str:
    # Code als UTF-8-Datei übergeben: Kommandozeilenargumente hängen von der Locale ab (Windows cp1252, Linux ascii).
    script = workdir / "netguard_check.js"
    script.write_text(code, encoding="utf-8")
    return subprocess.run([NODE, str(script)], capture_output=True, text=True, encoding="utf-8", timeout=30, check=True).stdout


def run_js(expression: str, tmp_path: Path):
    code = ('const input = {host: "pinned.example.com"};\n' + block("browser_probe.js") + "\nconsole.log(JSON.stringify(" + expression + "));")
    return json.loads(run_node(code, tmp_path))


@pytest.mark.skipif(NODE is None, reason="node fehlt")
def test_local_and_internal_names_are_blocked_even_with_tricks(tmp_path):
    hosts = ["localhost", "localhost.", "LOCALHOST", "foo.localhost", "router.home.arpa", "printer.lan", "nas.local", "x.internal",
             "intranet", "127.0.0.1", "[::1]", "[::ffff:7f00:1]", "10.0.0.5", "", "wiki.corp"]
    assert run_js(json.dumps(hosts) + ".map(isLocalName)", tmp_path) == [True] * len(hosts)


@pytest.mark.skipif(NODE is None, reason="node fehlt")
def test_public_names_stay_reachable(tmp_path):
    hosts = ["example.com", "www.example.co.uk", "cdn.example.org", "fonts.gstatic.com", "xn--bcher-kva.example"]
    assert run_js(json.dumps(hosts) + ".map(isLocalName)", tmp_path) == [False] * len(hosts)


@pytest.mark.skipif(NODE is None, reason="node fehlt")
def test_private_addresses_are_recognised_and_public_ones_are_not(tmp_path):
    private = ["127.0.0.1", "10.1.2.3", "172.16.0.1", "172.31.255.1", "192.168.1.1", "169.254.169.254", "100.64.0.1", "0.0.0.0",
               "::1", "::", "fe80::1", "fd12::1", "fc00::1", "::ffff:10.0.0.1", "224.0.0.1"]
    public = ["8.8.8.8", "93.184.216.34", "172.32.0.1", "172.15.0.1", "100.63.0.1", "2606:4700::1111"]
    assert run_js(json.dumps(private) + ".map(privateIp)", tmp_path) == [True] * len(private)
    assert run_js(json.dumps(public) + ".map(privateIp)", tmp_path) == [False] * len(public)


@pytest.mark.skipif(NODE is None, reason="node fehlt")
def test_names_resolving_privately_are_blocked_but_the_pinned_target_host_is_not_looked_up(tmp_path):
    code = ('const input = {host: "pinned.example.com"};\n' + block("browser_probe.js") + '''
dns.lookup = async (host) => (host === "evil.example.net" ? [{address: "192.168.1.1"}] : [{address: "93.184.216.34"}]);
(async () => console.log(JSON.stringify([await blockedHost("evil.example.net"), await blockedHost("good.example.net"),
  await blockedHost("pinned.example.com")])))();''')
    assert json.loads(run_node(code, tmp_path)) == [True, False, False]


@pytest.mark.skipif(NODE is None, reason="node fehlt")
def test_the_address_rules_match_the_python_guard(tmp_path):
    from claudios.core.guard import ip_allowed

    ips = ["64:ff9b::7f00:1", "64:ff9b::808:808", "2002:7f00:1::", "2002:808:808::", "::ffff:8.8.8.8", "::ffff:7f00:1", "192.0.0.1",
           "192.0.2.1", "198.18.0.1", "198.19.255.255", "198.20.0.1", "198.51.100.7", "203.0.113.9", "240.0.0.1", "255.255.255.255",
           "9.255.255.255", "11.0.0.0", "2001:db8::1", "2606:4700::1111", "2a00:1450:4001:81b::200e", "ff02::1", "fec0::1", "100::1", "::2",
           "1.1.1.1", "223.255.255.255", "100.128.0.1"]
    assert run_js(json.dumps(ips) + ".map(privateIp)", tmp_path) == [not ip_allowed(ip) for ip in ips]
    assert run_js('["", "x", "1.2.3", "fe80::1%eth0"].map(privateIp)', tmp_path) == [True] * 4


@pytest.mark.skipif(NODE is None, reason="node fehlt")
def test_a_failed_lookup_blocks_the_host(tmp_path):
    code = ('const input = {};\n' + block("browser_probe.js") + '''
dns.lookup = async () => { throw new Error("ENOTFOUND"); };
(async () => console.log(JSON.stringify(await blockedHost("weg.example.net"))))();''')
    assert json.loads(run_node(code, tmp_path)) is True


def test_every_browser_connection_goes_through_the_guard():
    # context.route() sieht keine Weiterleitungen: ohne den Proxy käme ein 302 auf 127.0.0.1 am lokalen Dienst an
    for name in SCRIPTS:
        text = (NPM / name).read_text("utf-8")
        assert text.count(".launch(") == 1 and "proxy: guard.proxy" in text and "await startGuard(" in text, name


@pytest.mark.skipif(NODE is None, reason="node fehlt")
def test_the_guard_only_tunnels_to_checked_addresses(tmp_path):
    code = ('const input = {host: "pinned.example.com", ip: "127.0.0.1"};\n' + block("browser_probe.js") + r'''
const seen = [];
const echo = net.createServer((s) => { s.on("error", () => {}); s.on("data", (d) => { seen.push(String(d).split("\r\n")[0]); s.write("echo"); }); });
dns.lookup = async (host) => ({"evil.example.net": [{address: "93.184.216.34", family: 4}, {address: "10.0.0.1", family: 4}]}[host] || []);
const ask = (port, text) => new Promise((resolve) => {
  let out = "";
  const s = net.connect(port, "127.0.0.1", () => s.write(text));
  s.on("data", (d) => { out += d; if (out.endsWith("Established\r\n\r\n")) { s.write("hallo"); } if (out.includes("echo")) { s.destroy(); } });
  s.on("error", () => {});
  s.on("close", () => resolve(out.split("\r\n")[0]));
});
echo.listen(0, "127.0.0.1", async () => {
  const local = echo.address().port;
  const guard = await startGuard();
  const chained = await startGuard(local);
  const port = Number(new URL(guard.proxy.server).port);
  const out = [];
  for (const target of ["127.0.0.1:" + local, "localhost:" + local, "[::1]:" + local, "evil.example.net:443", "weg.example.net:443",
    "pinned.example.com:80", "pinned.example.com:" + local]) {
    out.push(await ask(port, "CONNECT " + target + " HTTP/1.1\r\nHost: x\r\n\r\n"));
  }
  out.push(await ask(port, "GET http://127.0.0.1:" + local + "/ HTTP/1.1\r\nHost: x\r\n\r\n"));
  await ask(Number(new URL(chained.proxy.server).port), "CONNECT pinned.example.com:443 HTTP/1.1\r\nHost: x\r\n\r\n");
  guard.stop(); chained.stop(); echo.close();
  console.log(JSON.stringify({out, seen}));
});''')
    result = json.loads(run_node(code, tmp_path))
    assert result["out"] == ["HTTP/1.1 403 Forbidden"] * 6 + ["HTTP/1.1 200 Connection Established", ""]
    assert result["seen"] == ["hallo", "CONNECT pinned.example.com:443 HTTP/1.1"]


def test_webkit_on_macos_never_connects_by_itself():
    """macOS schickt WebKit-Verbindungen zu 127.0.0.1 am Proxy vorbei (Livetest): dort holt Playwright die Anfragen."""
    text = (NPM / "engine_probe.js").read_text("utf-8")
    assert 'name === "webkit" && process.platform === "darwin"' in text and "fetchOutside(name)" in text
    assert text.index("route.fetch(") < text.index("return route.continue()") and "context.routeWebSocket(" in text
