"""UI-Texte der Seite 'Dashboard'."""
from __future__ import annotations

from .strings import TEXTS

TEXTS["de"].update({
    "nav.dashboard": "Dashboard", "dash.title": "Dashboard", "dash.refresh": "Aktualisieren",
    "dash.empty": "Noch keine gespeicherten Prüfungen. Nach dem ersten Scan erscheint hier der Stand (der Verlauf ist auf der Seite Export & Verlauf einstellbar).",
    "dash.tile.sites": "Websites", "dash.tile.runs": "Prüfungen", "dash.tile.fixed": "Behoben", "dash.tile.crit": "Kritisch offen",
    "dash.lvl.crit": "Kritisch", "dash.lvl.warn": "Warnungen", "dash.lvl.ok": "In Ordnung",
    "dash.c.crit": "Kritisch", "dash.c.warn": "Warnungen", "dash.c.info": "Hinweise", "dash.scans": "{n} Prüfungen", "dash.fixed": "{n} behoben",
    "dash.last": "Letzte Prüfung: {when}", "dash.score": "Wertung {score}",
    "dash.compare": "Seit der Prüfung davor: {new} neu, {fixed} behoben, {same} unverändert",
    "dash.hint.stale": "Die letzte Prüfung ist {days} Tage her.", "dash.more": "… und {n} weitere",
    "dash.export": "Als CSV speichern …", "dash.delete": "Verlauf löschen", "dash.delete_ask": "Den gespeicherten Verlauf von {site} löschen?",
    "dash.sev.crit": "Kritisch", "dash.sev.warn": "Warnung", "dash.sev.info": "Hinweis"})
TEXTS["en"].update({
    "nav.dashboard": "Dashboard", "dash.title": "Dashboard", "dash.refresh": "Refresh",
    "dash.empty": "No saved scans yet. The status appears here after the first scan (history can be switched on the Export & history page).",
    "dash.tile.sites": "Websites", "dash.tile.runs": "Scans", "dash.tile.fixed": "Fixed", "dash.tile.crit": "Critical open",
    "dash.lvl.crit": "Critical", "dash.lvl.warn": "Warnings", "dash.lvl.ok": "OK",
    "dash.c.crit": "Critical", "dash.c.warn": "Warnings", "dash.c.info": "Notes", "dash.scans": "{n} scans", "dash.fixed": "{n} fixed",
    "dash.last": "Last scan: {when}", "dash.score": "Score {score}",
    "dash.compare": "Since the previous scan: {new} new, {fixed} fixed, {same} unchanged",
    "dash.hint.stale": "The last scan was {days} days ago.", "dash.more": "… and {n} more",
    "dash.export": "Save as CSV …", "dash.delete": "Delete history", "dash.delete_ask": "Delete the saved history of {site}?",
    "dash.sev.crit": "Critical", "dash.sev.warn": "Warning", "dash.sev.info": "Note"})
