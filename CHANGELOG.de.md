# Änderungsprotokoll

English version: [CHANGELOG.md](CHANGELOG.md)

## Unveröffentlicht

- **Sicherheit (Oberfläche):** Tooltips in der Ergebnisliste zeigen Text geprüfter Seiten wörtlich; vorher konnte Qt ihn als HTML deuten und Bilder laden.
- **Sicherheit (Browserprüfungen):** Jede Verbindung der Browser läuft jetzt durch einen lokalen Filter, der auch Weiterleitungen und WebSockets prüft und nur geprüfte öffentliche Adressen verbindet, auch in Firefox und WebKit (WebKit auf macOS mit eigenem Weg, weil macOS den Proxy dort umgeht). Scheitert die Namensauflösung, wird die Anfrage gesperrt.
- **Sicherheit (Schwärzung):** Auch zusammengesetzte Namen wie `access_token`, `DB_PASSWORD` oder `PHPSESSID` werden geschwärzt.
- **Google-Anmeldung:** Eine fremde Anfrage mit falschem state bricht die Anmeldung nicht mehr ab; Abmelden widerruft den Zugriff auch bei Google.
- **Werkzeuge:** Die Ausgabe externer Werkzeuge bleibt nur bis zum Limit im Speicher.
- **Build und Workflows:** Pakete im Programm-Build und in Workflows mit Schreibrecht haben feste Versionen mit SHA256 (`tools/requirements`); Workflows behalten das Zugriffstoken nach dem Checkout nicht mehr.
- **Repository:** Das Spiegeln von vnu markiert sein Release nicht mehr als neuestes (dort sucht der Updater); der Website-Workflow behält Zeilenenden; das deutsche Fehlerformular ist wieder gültig.
- **CONEJITO Framework 0.3.19:** Der Windows-Installer lässt sich wieder bauen (Fehler in der gemeinsamen Vorlage seit 0.3.15); der Release-Workflow installiert nur Pakete mit fester Version und SHA256, nutzt eine feste Inno-Setup-Version und überschreibt nie ein veröffentlichtes Release.

## 1.1.1

- **Fußzeile:** zeigt wieder die Zahl der Python-Zeilen; der Build schreibt `build_info.json`, vorher zeigte das Programm 0.
- **Oberfläche:** Seitenleiste ohne abgeschnittene Beschriftung, Fenstergröße, Fußzeile, Schließen-Kreuz in der Hilfe, Experten-Fenster, Dashboard (CONEJITO Framework 0.3.7/0.3.8).
- **Framework zur Laufzeit:** Seitenleiste und Dashboard kommen aus dem mitgelieferten CONEJITO Framework statt aus Kopien; das Framework gehört zum Paket und zum PyInstaller-Build.
- **Sicherheit:** minimatch im npm-Komponenten-Lock auf 11.0.10 aktualisiert (CVE-2026-141514).

## 1.1.0

- **Neue Prüfungen (passiv):** Adress-Varianten (http, www; `SEO-VAR-001`), Sitemap im Abgleich mit dem Crawl (`SEO-SMX-001`), Bilder (`HTM-IMG-002`), Caching und Kompression von CSS/JS (`SEO-ACH-001`), HTTP-Protokoll und Antwortzeit (`SEO-HTV-001`), HSTS-Preload und Zertifikatsnamen (`TLS-EXT-001`), Tastaturbedienung und Bewegung (`HTM-KEY-001`), Seitengewicht und blockierende Skripte (`SEO-WGT-001`), Barrierefreiheitserklärung (`PRV-BFS-001`), Global Privacy Control (`PRV-GPC-001`), BIMI (`DNS-BIM-001`), DANE/TLSA (`DNS-DAN-001`), Ablauf der Domains eingebundener Fremdskripte (`SEC-SUP-001`, nur mit dem RDAP-Schalter).
- **Neuer Dienst (optional):** Zertifikats-Logs über crt.sh (`SEC-CTL-001`, Schalter auf der Seite Externe Dienste, Standard aus, gesendet wird nur die registrierbare Domain).
- **Neue Prüfung (aktiv, Stufe 2):** CMS-Zusatzpfade für WordPress und Joomla (`SEC-CMX-001`), in einer eigenen Probe `probe_cms` und in der geprüften Liste der aktiven Prüfungen.
- **Browser-Prüfung (gemessen):** Tastaturbedienung in der Browser-Stichprobe: Tab-Stopps, sichtbarer Fokus, Sprunglink (`BRW-KEY-001`). Der Browserlauf legt zwischen den Seitenaufrufen zufällige Pausen ein (4 bis 9 Sekunden, Grenzen in `core/limits.py`) und drückt Tab einzeln, damit der Server keine Taktmuster sieht und die IP nicht gesperrt wird.
- **TLS-Prüfungen (sslyze, derselbe Lauf):** OCSP-Stapling und Must-Staple (`TLS-OCS-001`), eingebettete Zertifikats-Transparenz-Nachweise (`TLS-SCT-001`). Der passive sslyze-Lauf wird von den TLS-Prüfungen gemeinsam genutzt.
- **Basislinie für CI:** `tools/security-baseline.json` mit `tools/baseline.py`. Die Sicherheitsprüfung schlägt nur bei Funden fehl, die nicht in der Basislinie stehen.
- **Gatekeeper:** eine unverschlüsselte http-Anfrage ohne Weiterleitung (nur für die eigene Domain, zum Test der http-Variante) und der einzige zusätzliche Anfrage-Header `Sec-GPC`; alles andere bleibt verboten.
- **Mac:** Die per Download eingerichteten Werkzeuge laufen auf dem Mac (siehe 1.0.0).

## 1.0.0 (unveröffentlicht)

- **Oberfläche:** dunkles Design (Entwurf B): Symbolleiste mit Beschriftung und Logo, neuer Startscreen, Hilfe mit Inhaltsverzeichnis und gemeinsamer Suche, Wertungsring und Kategorie-Karten auf der Ergebnisseite, Erklärspalte neben der Befundliste.
- **macOS:** CLAUDIOS läuft auf dem Mac (Apple-Chip): Daten in `~/Library/Application Support/CLAUDIOS`, API-Schlüssel im Schlüsselbund (Security-Framework, keine Kommandozeile), Mac-Schriften, die Update-Prüfung öffnet die Release-Seite, Deinstallationshinweis für die App. Der Release-Ablauf baut `CLAUDIOS.app` (ad-hoc signiert), führt den Selbsttest darauf aus und veröffentlicht `CLAUDIOS_v<Version>_Mac.zip` mit Prüfsumme; die CI-Tests laufen auf Linux, Windows und macOS. Die per Download eingerichteten Werkzeuge (Java, Node, Validatoren, ZAP, ESLint/Stylelint/retire.js, Playwright) werden auch auf dem Mac eingerichtet: Die Sperrdatei hat Varianten je System mit Prüfsummen, tar.gz-Archive werden sicher entpackt (Links nur innerhalb des Ziels, Ausführrecht bleibt), und der Release-Lauf richtet jedes Werkzeug auf einem Mac ein und startet es. sslyze läuft dort in einer eigenen Kopie von Python (python-build-standalone, Prüfsumme aus der Sperrdatei).
- **Selbsttest:** `CLAUDIOS.exe --selftest` schreibt einen JSON-Statusbericht (alle Module importierbar, mitgelieferte Dateien, DNS über HTTPS, Prüfregister, beschreibbarer Datenordner, echter Rundlauf durch die Windows-Anmeldedaten-Verwaltung, Hauptfenster gezeichnet). Der Windows-Build führt ihn am gebauten und am still installierten Programm aus, deinstalliert danach und lädt die Berichte hoch.
- **Sicherheit:** Die Browser-Skripte sperren jetzt lokale und interne Namen (`localhost.`, `*.localhost`, `*.lan`, `*.home.arpa`, Namen ohne Punkt) und jeden Host, dessen DNS-Antwort privat ist (Router, NAS, Cloud-Metadatenadresse), in allen vier Skripten gleich; der ZAP-API-Schlüssel wird in einer privaten Datei statt auf der Kommandozeile übergeben; Bildschirmfotos werden von der Platte gelöscht, wenn sich die DNS-Antwort während des Laufs geändert hat.
- **Installer und CI:** Dialog für Update, Reparatur und Zurückstellen wie bei CLAUDIA (nie bei stillen Updates), alte Programmdateien werden beim Update entfernt; Actions auf Commit-Hashes festgelegt; der Release-Ablauf testet zuerst und veröffentlicht Prüfsummen; CI auf Linux und Windows; wöchentliche Sicherheitsprüfung mit Gitleaks über die ganze Historie.

## 0.1.0 (unveröffentlicht)

- **Kern:** HTTPS-Gatekeeper mit DoH und IP-Bindung, Crawler (6 Ebenen), feste Grenzen, manipulationssicheres Scan-Protokoll mit Kontrollwert, Berichte.
- **Prüfungen:** HTML, Barrierefreiheit und Formulare, Sicherheits-Header und Cookies, `security.txt`, DNS- und E-Mail-Sicherheit (auch die MTA-STS-Richtliniendatei), Links, Takeover-Hinweise und Fingerprints, ads.txt, CORS, Cache-Control, Datenschutz und Qualität des Cookie-Banners, SEO (auch robots.txt im Detail, strukturierte Daten in der Tiefe, URL-Struktur, Klicktiefe, dünne Inhalte, Favicon, lokales SEO, Shops, internationales SEO), KI-Crawler und `llms.txt`, TLS-Zertifikat.
- **Werkzeug-Prüfungen:** W3C Nu Html Checker, W3C CSS Validator, ESLint, Stylelint, retire.js, sslyze (Protokolle, Cipher, Angriffstests der Stufe 2), Chromium-Prüfungen mit axe-core, optionaler Vergleich mit Firefox und WebKit, passives OWASP ZAP (Stufe 2).
- **Stufe 2:** Google-Anmeldung (Lesezugriff), Live-Prüfung der Property vor jedem Scan, Beleg für einen Host, 15 Minuten und einmal, Search-Console-Daten, feste Pfadliste, 12 Scans pro Domain und Tag.
- **Missbrauchsschutz:** strengere Eingaberegeln, Gesamtzeitbudget und Mindestpause für Browser, ZAP und sslyze, Erkennung von DNS-Rebinding, Verwerfen der Daten von Fremd-Hosts mit nicht öffentlicher Adresse, 30 s Abkühlzeit mit Countdown, 5 Scans pro Domain und Tag in Stufe 1.
- **Windows-Oberfläche (DE/EN):** Scan-Seite mit Stufenanzeige, Profilerklärungen, Experteneinstellungen für externe Dienste (vor jedem Scan erneut gefragt) und Scrollbalken, Befunde-Seite mit Filtern und Details, Export-Seite (CSV, Excel, PDF, ZIP mit Schwerpunkt-Prompt), optionaler Verlauf mit Vergleich, Seite „Externe Dienste“, Komponenten-Manager mit Prüfsummen, Entfernen mit Auswahl, Inno-Setup-Installer.
- **Optionale Dienste (standardmäßig aus):** RDAP-Domainablauf, Google Safe Browsing (eigener Schlüssel), PageSpeed Insights (eigener Schlüssel empfohlen); lokale Screenshots.
- **Windows-Build:** PyInstaller-Ordner-Build und Installer in der CI; eine feste Python-Laufzeit für sslyze im installierten Programm; ausdrückliches Einbinden der Module, die DNS über HTTPS braucht. Erster Test unter Windows 10 durchgeführt, Korrekturen laufen.
