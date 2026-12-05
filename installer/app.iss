; CLAUDIOS-Installer: die gemeinsame Vorlage des CONEJITO Frameworks (conejito_fw_setup\template.iss) mit den Angaben von CLAUDIOS.
; Die Vorlage regelt Installation nur für den aktuellen Benutzer, SmartScreen-Hinweis, Update-, Reparatur- und Downgrade-Abfrage,
; das stille Update im Programm, das Entfernen alter Programmdateien und die Deinstallation (Werkzeuge und Cache immer;
; Einstellungen, Verlauf und Verbindungen in %LOCALAPPDATA%\CLAUDIOS\config nur nach Rückfrage; das Scan-Protokoll
; logs\audit.jsonl bleibt immer, damit die Tageslimits gelten; Berichte in Dokumente nie).
; Die Version kommt vom Build (/DAppVersion=...). Die AppId bleibt gleich, damit bestehende Installationen aktualisiert werden.
; Lizenz und Hinweise liegen im Programmordner (der Build kopiert sie neben die Programmdatei, siehe build-windows.yml).

#define AppShortName "CLAUDIOS"
#define AppFullName "CLAUDIOS - Website-Checks-SEO-Diagnostics"
#define AppGuid "6E1D2B34-7C59-4C0A-9F3A-2D5B8E41A7C9"
#define AppExe "CLAUDIOS.exe"
#define AppIcon "art\app.ico"
#define AuthorName "conejito-vipe"
#define LicenseDe "..\LICENSE.de.txt"
#define AppSrcDir "..\dist\CLAUDIOS"
#define AppArtDir "art"
#define WizardSmallFile "wizard-small.bmp"
#define PersonalDir "{localappdata}\CLAUDIOS\config"
#define KeepAuditLog 1

#include "..\conejito_fw_setup\template.iss"
