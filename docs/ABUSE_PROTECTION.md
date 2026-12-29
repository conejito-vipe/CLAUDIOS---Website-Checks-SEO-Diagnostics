# Abuse protection in CLAUDIOS

Deutsche Fassung: [ABUSE_PROTECTION.de.md](ABUSE_PROTECTION.de.md)

This document describes how CLAUDIOS prevents being used against foreign websites or the user's own network, and where these protections end. It complements [THREAT_MODEL.md](../THREAT_MODEL.md).

## Layers

| Layer | Effect | File |
|---|---|---|
| Input | One domain, HTTPS only, port 443, strict host name rules, no local suffixes, no IP addresses, Punycode. `http://` typed in the scan field becomes `https://`, nothing else is relaxed | `core/guard.py`, `ui/urlinput.py` |
| Self-declaration / level 2 | Level 1 only with the check mark. Level 2 only with a proof from the live check of the Search Console properties: valid for one host and one property, 15 minutes, one use | `core/proof.py`, `gsc/session.py` |
| Quota | Cool-down 30 s (shown as a countdown), 5 scans per hour, 5 (level 1) or 12 (level 2) per domain and day | `core/quota.py`, `core/limits.py` |
| Scan log | Hash chain plus a control value in the Windows Credential Manager. A deleted or changed log blocks scans for 3 hours | `core/audit_log.py`, `core/audit_anchor.py` |
| Gatekeeper | Every own request passes here: DNS only over DoH, all addresses must be public, connection to the verified IP, rate and size limits | `core/net.py` |
| Tools | Browser, ZAP and sslyze: total budget 1,800 s, 15 s pause between runs, at most 4 runs per kind and scan | `core/toolbudget.py`, `core/toolrunner.py` |
| DNS rebinding | The resolution is re-checked before and after the ZAP run and the Firefox/WebKit run. The Chromium run pins the target host to the verified IP. Embedded IPv4 addresses in NAT64 and 6to4 addresses are judged by the IPv4 address | `core/rebind.py`, `core/guard.py`, `checks/_browser.py` |
| Third-party hosts | Hosts that browser and ZAP resolved themselves are checked afterwards. If one points to a non-public address its data is discarded and it is reported (`BRW-FRN-001`) | `core/foreign.py` |
| Optional services | Off by default, switched on only after a confirmation, asked again before every scan. See [EXTERNAL_SERVICES.md](EXTERNAL_SERVICES.md) | `core/services.py`, `core/thirdparty.py`, `ui/expert_box.py` |

## Limits (residual risks)

- **The proof and the control value are friction, not protection against a developer.** Whoever changes the source code or deletes log and control value gets around them. A fresh installation looks the same.
- **ZAP resolves third-party names itself.** Browser connections run through a local filter (`startGuard` in the browser scripts) that connects only to the public address it has just checked, also after redirects and for WebSockets. In the ZAP run the filter only checks the name before it hands the connection to ZAP, which resolves it again: a name that changes in between is detected afterwards (`BRW-FRN-001`), not prevented.
- **The target host is not pinned to the IP verified by the gatekeeper in the ZAP run and in the Firefox/WebKit run** (Chromium is pinned). Firefox and WebKit still reach only public addresses, checked by the filter; in addition the resolution is checked before and after the run (`core/rebind.py`). On macOS, WebKit sends connections to 127.0.0.1 past every proxy; there Playwright fetches its requests through the filter and WebSockets are checked before connecting. WebSockets opened inside a web worker are not covered there.
- **The budget does not count the ZAP daemon itself**, only the browser script through ZAP.
- **A rejected tool run shows as `skipped:tool_failed`.** The reason (`budget`) appears only in the log.
- **Unverified on Windows:** writing the control value to the Credential Manager. The ZAP interface `core/view/hosts` was verified on Linux.

## How it is tested

The tests `test_abuse_protection.py`, `test_audit_anchor.py`, `test_rebinding.py`, `test_foreign_hosts.py` and `test_tool_budget.py` cover the layers. An allow-list in a test prevents new active checks or level-2 probes from appearing unnoticed.

## Do not touch the scan log by hand

The scan log (`audit.jsonl` in the `logs` folder) is chained with hashes and has a control value in the Windows Credential Manager. If the file is edited, replaced by a copy, moved or deleted (or if the CLAUDIOS data folder is deleted while the control value stays), the program treats this as tampering and blocks new scans for 3 hours. Copy the file only as a backup and leave the original in place. The uninstall function keeps the log on purpose.
