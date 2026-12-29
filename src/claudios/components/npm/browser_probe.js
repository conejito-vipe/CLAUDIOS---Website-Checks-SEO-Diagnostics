"use strict";
// Browser-Probe für Claudios: lädt eine Stichprobe von Seiten in Chromium und schreibt ein JSON-Ergebnis.
// Aufruf: node browser_probe.js eingabe.json ausgabe.json
// Sicherheitsregeln: Zertifikatsfehler werden nie ignoriert, Service Worker sind blockiert, Anfragen über
// unverschlüsseltes HTTP und an lokale Namen oder IP-Adressen werden abgebrochen, der Zielhost ist auf die
// vorher geprüfte öffentliche IP festgelegt, Cookies werden nur mit Namen und Flags gespeichert (nie Werte).

const fs = require("fs");
const { chromium } = require("playwright");

const input = JSON.parse(fs.readFileSync(process.argv[2], "utf8"));
const outPath = process.argv[3];
const WIDTHS = [360, 768, 1280];
const REG = String(input.registrable || "").toLowerCase();
const AXE = input.axe ? fs.readFileSync(require.resolve("axe-core/axe.min.js"), "utf8") : null;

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
// Menschenähnliche Pausen: zufällige Abstände zwischen Aktionen und zwischen Seitenaufrufen, damit der Server
// keine Taktmuster sieht. Grenzen kommen aus den Limits (input.pause_ms).
const PAUSE = input.pause_ms || [4000, 9000];
const jitter = (min, max) => min + Math.floor(Math.random() * (max - min + 1));
const KEY_STEPS = 12;
const FOCUSABLE = new Set(["a", "button", "input", "select", "textarea", "summary"]);

// Tastaturbedienung: Tab-Reihenfolge, sichtbarer Fokus und Sprunglink (Aktivierung per Enter).
async function keyboardProbe(page) {
  const rec = { steps: [], skip_link: false, skip_link_works: null, error: null };
  try {
    await page.evaluate(() => { if (document.activeElement && document.activeElement.blur) { document.activeElement.blur(); } window.scrollTo(0, 0); });
    await sleep(jitter(800, 1500));
    for (let i = 0; i < KEY_STEPS; i++) {
      await page.keyboard.press("Tab");
      await sleep(jitter(250, 600));
      const s = await page.evaluate(() => {
        const el = document.activeElement;
        if (!el || el === document.body || el === document.documentElement) { return null; }
        const cs = getComputedStyle(el);
        let visibleFocus = false;
        try { visibleFocus = el.matches(":focus-visible"); } catch (e) { visibleFocus = false; }
        return {
          tag: el.tagName.toLowerCase(), text: String(el.innerText || el.getAttribute("aria-label") || "").trim().slice(0, 60),
          href: String(el.getAttribute("href") || "").slice(0, 200),
          indicator: (cs.outlineStyle !== "none" && parseFloat(cs.outlineWidth) > 0) || cs.boxShadow !== "none",
          focus_visible: visibleFocus,
        };
      });
      if (!s) { break; }
      rec.steps.push(s);
    }
    const first = rec.steps[0];
    if (first && first.href.startsWith("#") && first.href.length > 1) {
      // Sprunglink erneut vom Seitenanfang aus anspringen und mit Enter aktivieren
      rec.skip_link = true;
      await page.evaluate(() => { if (document.activeElement && document.activeElement.blur) { document.activeElement.blur(); } window.scrollTo(0, 0); });
      await sleep(jitter(400, 800));
      await page.keyboard.press("Tab");
      await sleep(jitter(250, 600));
      await page.keyboard.press("Enter");
      await sleep(jitter(300, 600));
      rec.skip_link_works = await page.evaluate((id) => {
        const target = document.getElementById(id);
        const el = document.activeElement;
        return !!target && !!el && (el === target || target.contains(el) || el.id === id);
      }, first.href.slice(1));
    }
  } catch (e) {
    rec.error = message(e);
  }
  return rec;
}

async function checkPage(browser, url, ua) {
  const rec = {
    url, final_url: "", status: null, error: null, console: [], page_errors: [], failed: [], bad_status: [],
    third_party: {}, insecure_blocked: [], cookies: [], axe: null, axe_error: null, overflow: {}, metrics: {}, keyboard: null,
  };
  const context = await browser.newContext({
    userAgent: ua, viewport: { width: 1280, height: 800 }, serviceWorkers: "block", acceptDownloads: false,
  });
  let requests = 0;
  let bytes = 0;
  try {
    await context.addInitScript(() => {
      window.__m = { lcp: 0, cls: 0 };
      try {
        new PerformanceObserver((list) => {
          for (const e of list.getEntries()) { window.__m.lcp = e.startTime; }
        }).observe({ type: "largest-contentful-paint", buffered: true });
        new PerformanceObserver((list) => {
          for (const e of list.getEntries()) { if (!e.hadRecentInput) { window.__m.cls += e.value; } }
        }).observe({ type: "layout-shift", buffered: true });
      } catch (e) { /* Messung nicht verfügbar */ }
    });
    await context.route("**/*", async (route) => {
      let u;
      try { u = new URL(route.request().url()); } catch (e) { return route.abort(); }
      const host = u.hostname.toLowerCase();
      if (u.protocol === "http:") {
        if (rec.insecure_blocked.length < 10) { rec.insecure_blocked.push(u.href.slice(0, 200)); }
        return route.abort();
      }
      if (u.protocol === "https:" && await blockedHost(host)) { return route.abort(); }
      return route.continue();
    });
    const page = await context.newPage();
    page.on("console", (m) => {
      if ((m.type() === "error" || m.type() === "warning") && rec.console.length < 20) {
        rec.console.push({ type: m.type(), text: m.text().slice(0, 200) });
      }
    });
    page.on("pageerror", (e) => { if (rec.page_errors.length < 10) { rec.page_errors.push(message(e)); } });
    page.on("requestfailed", (r) => {
      if (r.url().startsWith("http:") || rec.failed.length >= 20) { return; }
      rec.failed.push({ url: r.url().slice(0, 200), reason: ((r.failure() || {}).errorText || "").slice(0, 80) });
    });
    page.on("response", (r) => {
      requests += 1;
      const length = parseInt(r.headers()["content-length"] || "0", 10);
      if (length > 0) { bytes += length; }
      if (r.status() >= 400 && rec.bad_status.length < 20) {
        rec.bad_status.push({ url: r.url().slice(0, 200), status: r.status() });
      }
      let host = "";
      try { host = new URL(r.url()).hostname.toLowerCase(); } catch (e) { host = ""; }
      if (host && !sameSite(host)) { rec.third_party[host] = (rec.third_party[host] || 0) + 1; }
    });

    const response = await page.goto(url, { waitUntil: "load", timeout: 30000 });
    rec.status = response ? response.status() : null;
    rec.final_url = page.url();
    await page.waitForLoadState("networkidle", { timeout: 5000 }).catch(() => {});
    await sleep(1000);
    let finalHost = "";
    try { finalHost = new URL(page.url()).hostname.toLowerCase(); } catch (e) { finalHost = ""; }
    if (!sameSite(finalHost)) { rec.error = "offsite_redirect"; return rec; }

    const cookies = await context.cookies();
    rec.cookies = cookies.slice(0, 100).map((c) => ({
      name: String(c.name).slice(0, 100), secure: c.secure, httpOnly: c.httpOnly, sameSite: c.sameSite,
      domain: String(c.domain).slice(0, 100),
    }));
    const m = await page.evaluate(() => window.__m || { lcp: 0, cls: 0 });
    rec.metrics = { lcp: Math.round(m.lcp), cls: Math.round(m.cls * 1000) / 1000, requests, bytes };

    if (AXE) {
      try {
        await page.evaluate(AXE);
        if (!(await page.evaluate(() => typeof window.axe !== "undefined"))) {
          await page.addScriptTag({ content: AXE });
        }
        rec.axe = await page.evaluate(async () => {
          const result = await window.axe.run(document, {
            runOnly: { type: "tag", values: ["wcag2a", "wcag2aa", "wcag21a", "wcag21aa", "wcag22aa"] },
            resultTypes: ["violations"],
          });
          return result.violations.map((v) => ({
            id: v.id, impact: v.impact, help: String(v.help).slice(0, 120), url: v.helpUrl, nodes: v.nodes.length,
          }));
        });
      } catch (e) { rec.axe_error = message(e); }
    }

    for (const width of WIDTHS) {
      await page.setViewportSize({ width, height: 800 });
      await sleep(300);
      rec.overflow[String(width)] = await page.evaluate(
        () => document.documentElement.scrollWidth > window.innerWidth + 1);
    }
    await page.setViewportSize({ width: 1280, height: 800 });
    rec.keyboard = await keyboardProbe(page);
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
    const args = [];
    if (input.ip) { args.push("--host-resolver-rules=MAP " + input.host + " " + input.ip); }
    guard = await startGuard();
    browser = await chromium.launch({ headless: true, args, proxy: guard.proxy });
    result.browser = browser.version();
    const ua = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/" +
      result.browser + " Safari/537.36 " + input.ua_suffix;
    for (const url of input.urls) {
      result.pages.push(await checkPage(browser, url, ua));
      await sleep(jitter(PAUSE[0], PAUSE[1]));
    }
  } catch (e) {
    result.error = message(e);
  } finally {
    if (browser) { await browser.close().catch(() => {}); }
    if (guard) { guard.stop(); }
  }
  fs.writeFileSync(outPath, JSON.stringify(result));
})();
