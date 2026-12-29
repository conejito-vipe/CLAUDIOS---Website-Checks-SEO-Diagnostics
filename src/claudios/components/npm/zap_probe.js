"use strict";
// ZAP-Probe für Claudios: lädt eine Stichprobe von Seiten in Chromium, das durch einen lokalen ZAP-Proxy läuft.
// Aufruf: node zap_probe.js eingabe.json ausgabe.json
// Zertifikate: Das Root-Zertifikat von ZAP wird NICHT installiert. Chromium bekommt nur den SPKI-Hash dieses einen
// Zertifikats für diesen einen Lauf (Pin). Andere Zertifikatsfehler werden nie ignoriert.
// Sicherheitsregeln wie in browser_probe.js: Service Worker blockiert, frisches Profil je Seite, Anfragen über
// unverschlüsseltes HTTP und an lokale Namen oder IP-Adressen werden abgebrochen.

const fs = require("fs");
const crypto = require("crypto");
const { chromium } = require("playwright");

const input = JSON.parse(fs.readFileSync(process.argv[2], "utf8"));
const outPath = process.argv[3];
const REG = String(input.registrable || "").toLowerCase();

const sleep = (ms) => new Promise((resolve) => setTimeout(resolve, ms));
const sameSite = (host) => host === REG || host.endsWith("." + REG);
// BEGIN-NETGUARD (in allen Browser-Skripten identisch; tests/test_netguard_js.py prüft das)
const dns = require("dns").promises;
const http = require("http");
const net = require("net");
const LOCAL_SUFFIXES = [".localhost", ".local", ".internal", ".lan", ".home", ".home.arpa", ".corp", ".intranet", ".private"];
const isLocalName = (raw) => {
  const host = String(raw).toLowerCase().replace(/\.+$/, "");
  return host === "" || host === "localhost" || !host.includes(".") || host.startsWith("[") ||
    /^\d+\.\d+\.\d+\.\d+$/.test(host) || LOCAL_SUFFIXES.some((s) => host.endsWith(s));
};
// Nicht öffentliche Bereiche wie core/guard.py (ip_allowed). IPv6: nur 2000::/3 ist öffentlich, davon gehen die Ausnahmen ab.
const PRIVATE_V4 = [["0.0.0.0", 8], ["10.0.0.0", 8], ["100.64.0.0", 10], ["127.0.0.0", 8], ["169.254.0.0", 16], ["172.16.0.0", 12],
  ["192.0.0.0", 24], ["192.0.2.0", 24], ["192.88.99.0", 24], ["192.168.0.0", 16], ["198.18.0.0", 15], ["198.51.100.0", 24],
  ["203.0.113.0", 24], ["224.0.0.0", 3]];
const v4number = (ip) => ip.split(".").reduce((n, part) => n * 256 + Number(part), 0);
const privateV4 = (ip) => PRIVATE_V4.some(([base, bits]) => {
  const size = 2 ** (32 - bits);
  return Math.floor(v4number(ip) / size) === Math.floor(v4number(base) / size);
});
const v6groups = (ip) => {
  const text = ip.replace(/(\d+)\.(\d+)\.(\d+)\.(\d+)$/, (_, a, b, c, d) =>
    (Number(a) * 256 + Number(b)).toString(16) + ":" + (Number(c) * 256 + Number(d)).toString(16));
  const [head, tail] = text.split("::").map((part) => (part ? part.split(":") : []));
  const all = tail ? [...head, ...Array(8 - head.length - tail.length).fill("0"), ...tail] : head;
  return all.map((group) => parseInt(group, 16));
};
const v4text = (a, b) => [a >> 8, a & 255, b >> 8, b & 255].join(".");
const privateIp = (raw) => {
  const ip = String(raw).toLowerCase().split("%")[0];
  if (net.isIPv4(ip)) { return privateV4(ip); }
  if (!net.isIPv6(ip)) { return true; }
  const g = v6groups(ip);
  const zero = (from, to) => g.slice(from, to).every((x) => x === 0);
  // IPv4-gemappt, NAT64 und 6to4 tragen eine IPv4-Adresse in sich: diese entscheidet
  if ((zero(0, 5) && g[5] === 0xffff) || (g[0] === 0x64 && g[1] === 0xff9b && zero(2, 6))) { return privateV4(v4text(g[6], g[7])); }
  if (g[0] === 0x2002) { return privateV4(v4text(g[1], g[2])); }
  return (g[0] & 0xe000) !== 0x2000 || (g[0] === 0x2001 && (g[1] < 0x200 || g[1] === 0xdb8)) || (g[0] === 0x3fff && g[1] < 0x1000);
};
const dnsCache = new Map();
// Adressen eines Namens; leer, wenn die Auflösung scheitert oder auch nur eine Adresse nicht öffentlich ist (im Zweifel gesperrt).
const publicAddresses = async (host) => {
  if (!dnsCache.has(host)) {
    dnsCache.set(host, dns.lookup(host, { all: true }).catch(() => { dnsCache.delete(host); return []; }));
  }
  const list = await dnsCache.get(host);
  return list.some((r) => privateIp(r.address)) ? [] : list;
};
const resolvesPrivate = async (host) => (await publicAddresses(host)).length === 0;
// Blockiert lokale Namen und Namen, die auf private Adressen zeigen. Der geprüfte Zielhost (input.host) ist per IP festgelegt.
const blockedHost = async (host) => isLocalName(host) || (host !== String(input.host || "").toLowerCase() && await resolvesPrivate(host));
// context.route() sieht weder Weiterleitungen noch WebSockets. Deshalb läuft jede Verbindung des Browsers durch diesen Proxy auf
// 127.0.0.1: nur Tunnel (HTTPS, WSS), nur zu geprüften öffentlichen Adressen, verbunden wird genau mit der geprüften Adresse.
// upstream: Port eines weiteren lokalen Proxys (ZAP), der die Verbindung dann selbst aufbaut.
const startGuard = (upstream) => new Promise((resolve, reject) => {
  const sockets = new Set();
  const track = (socket) => { sockets.add(socket); socket.on("error", () => {}); socket.on("close", () => sockets.delete(socket)); };
  const server = http.createServer((req) => req.socket.destroy());  // unverschlüsseltes HTTP: nie
  server.on("connection", track);
  server.on("connect", async (req, client, head) => {
    const refuse = (status) => client.end("HTTP/1.1 " + status + "\r\nContent-Length: 0\r\nConnection: close\r\n\r\n");
    let host = "";
    let port = 0;
    try {
      const u = new URL("https://" + req.url);
      host = u.hostname.toLowerCase();
      port = Number(u.port || 443);
    } catch (e) { return refuse("400 Bad Request"); }
    if (isLocalName(host) || port === 80) { return refuse("403 Forbidden"); }
    const pinned = input.ip && host === String(input.host || "").toLowerCase();
    const list = pinned ? [{ address: input.ip, family: net.isIP(input.ip) }] : await publicAddresses(host);
    if (!list.length) { return refuse("403 Forbidden"); }
    if (client.destroyed) { return undefined; }
    const target = upstream ? { host: "127.0.0.1", port: upstream } : {
      host, port, lookup: (name, options, done) => (options.all ? done(null, list) : done(null, list[0].address, list[0].family)),
    };
    let open = false;
    const remote = net.connect(target, () => {
      open = true;
      if (upstream) {
        remote.write("CONNECT " + host + ":" + port + " HTTP/1.1\r\nHost: " + host + ":" + port + "\r\n\r\n");
      } else {
        client.write("HTTP/1.1 200 Connection Established\r\n\r\n");
      }
      if (head.length) { remote.write(head); }
      remote.pipe(client);
      client.pipe(remote);
    });
    track(remote);
    remote.on("close", () => { if (open) { client.destroy(); } else { refuse("502 Bad Gateway"); } });
    client.on("close", () => remote.destroy());
    return undefined;
  });
  server.on("error", reject);
  server.listen(0, "127.0.0.1", () => resolve({
    proxy: { server: "http://127.0.0.1:" + server.address().port },
    stop: () => { server.close(); sockets.forEach((socket) => socket.destroy()); },
  }));
});
// END-NETGUARD
const message = (e) => String((e && e.message) || e).slice(0, 200);

function spkiHash(pemPath) {
  const cert = new crypto.X509Certificate(fs.readFileSync(pemPath));
  const der = cert.publicKey.export({ type: "spki", format: "der" });
  return crypto.createHash("sha256").update(der).digest("base64");
}

async function visit(browser, url, ua) {
  const rec = { url, status: null, error: null };
  const context = await browser.newContext({ userAgent: ua, serviceWorkers: "block", acceptDownloads: false });
  try {
    await context.route("**/*", async (route) => {
      let u;
      try { u = new URL(route.request().url()); } catch (e) { return route.abort(); }
      const host = u.hostname.toLowerCase();
      if (u.protocol === "http:") { return route.abort(); }
      if (u.protocol === "https:" && await blockedHost(host)) { return route.abort(); }
      return route.continue();
    });
    const page = await context.newPage();
    const response = await page.goto(url, { waitUntil: "load", timeout: 30000 });
    rec.status = response ? response.status() : null;
    await page.waitForLoadState("networkidle", { timeout: 5000 }).catch(() => {});
    await sleep(1000);
    let finalHost = "";
    try { finalHost = new URL(page.url()).hostname.toLowerCase(); } catch (e) { finalHost = ""; }
    if (!sameSite(finalHost)) { rec.error = "offsite_redirect"; }
  } catch (e) {
    rec.error = message(e);
  } finally {
    await context.close().catch(() => {});
  }
  return rec;
}

(async () => {
  const result = { browser: "", error: null, pages: [] };
  let browser = null;
  let guard = null;
  try {
    const pin = spkiHash(input.cert_path);
    guard = await startGuard(Number(input.proxy_port));  // Browser -> Schutz -> ZAP
    browser = await chromium.launch({
      headless: true,
      proxy: guard.proxy,
      args: ["--ignore-certificate-errors-spki-list=" + pin],
    });
    result.browser = browser.version();
    const ua = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Safari/537.36 " +
      input.ua_suffix;
    for (const url of input.urls) {
      result.pages.push(await visit(browser, url, ua));
      await sleep(700);
    }
  } catch (e) {
    result.error = message(e);
  } finally {
    if (browser) { await browser.close().catch(() => {}); }
    if (guard) { guard.stop(); }
  }
  fs.writeFileSync(outPath, JSON.stringify(result));
})();
