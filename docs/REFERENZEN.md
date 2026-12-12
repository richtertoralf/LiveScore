# Referenzprüfung und Portwahl

Lesende Bestandsaufnahme auf einem Entwicklungsrechner, 28./29.09.2026.
Keine fremden Dateien oder Dienste wurden verändert.

## Untersuchte Muster

| Projekt | Gelesene Bereiche | Entscheidung für LiveScore |
|---|---|---|
| externe Grafik | README, Konfiguration, Zustandsrouten, Publisher, WebSocket-Verwaltung, Tests | FastAPI liefert statische UI und REST; vollständiger Initialsnapshot und weitere Snapshots über einen WebSocket. Reconnect lädt den autoritativen Zustand. |
| mediamtxMonitor | README, `bin/monitoring_api.py`, `config/collector.yaml`, `systemd/mediamtx-api.service`, Struktur und Betriebshinweise | Kleine Python-Anwendung, zentrale Serverkonfiguration, statisches Frontend, expliziter Startbefehl. Optionales systemd-Beispiel ohne systemweiten Installer. |
| winlaufen-web | AGENTS, Struktur, Entwicklungs-/Installationsdokumentation, Portangaben | Stabile Config und Nutzerdaten getrennt vom Code, nachvollziehbare Betriebsanleitung, Tests ohne produktive Daten. Java-/Modularchitektur wird nicht übernommen. |
| weitere Produktionsanwendungen | README, Installations- und Betriebshinweise, Portsuche | Vorhandene Media-, Monitor- und Verwaltungsports berücksichtigen; keine Kopplung oder Integration. |

Die untersuchten Routen der externen Grafik lesen, ändern und schreiben teilweise
Redis-JSON und senden danach Snapshots. Eine für LiveScore übernehmbare
Revisions- oder Lock-Absicherung war dort nicht vorhanden. LiveScore ergänzt
deshalb einen zentralen Mutation-Lock, persistierte Revisionen, eine Prozesssperre
und Request-IDs. Redis, Runner-Prozesse und sportspezifische Projektionen werden
nicht übernommen.

Die externe Grafik sendet Snapshots nacheinander an die Browser. LiveScore
verwendet stattdessen je Verbindung eine kleine Warteschlange für den neuesten
Snapshot sowie ein Sendetimeout, damit langsame Browser andere Bediener nicht
aufhalten. Es bleibt ein einzelner lokaler Prozess mit einer JSON-Datei.

## Portwahl

**LiveScore verwendet standardmäßig 8730.** Der Port war bei der Bestandsaufnahme
frei und in den gezielt geprüften Projektkonfigurationen nicht reserviert. 8080
und 8081 sind in anderen Anwendungen der Produktfamilie vorgesehen und deshalb
kein LiveScore-Standard. Ein gemeinsamer Reverse Proxy wurde nicht vorausgesetzt;
die geprüften Anwendungen liefern ihre Oberflächen mit dem jeweils eigenen
Webserver aus. Das ist eine Momentaufnahme, keine globale Portreservierung.
Host, Port und Datenpfad bleiben über `config/livescore.yml` einstellbar. Es
wurden keine bestehenden Ports, Proxy-Konfigurationen oder Dienste verändert.

## Installer, Upgrade und Web-Version

Für den Deployment-Stand wurden zusätzlich ausschließlich lesend untersucht:

- **winlaufen-web:** `installer/linux/install.sh`, `uninstall.sh`, Installer-Tests
  sowie die Footer in Bridge-Control und Web-Viewer. Übernommen: Trennung
  `/opt` / `/etc` / `/var/lib`, eigenes Dienstkonto, Staging-Root ohne Hostdienste,
  Config-Erhalt, Daten behalten beim Uninstall und ausdrückliches `--purge`.
  Der kleine Versionsfooter wird hier über eine öffentliche API statt Maven erzeugt.
- **race-vision:** `install.sh`, `upgrade.sh`, `uninstall.sh`, Installer-Bibliothek.
  Übernommen: GitHub/main bzw. lokale `--source`, neue venv vor Umschalten prüfen,
  Rollback bei Startfehler, `/usr/local/bin`-CLI und geschützte Betreiberverzeichnisse.
- **externe Grafik:** Installer, Upgrader und Lifecycle-/Versions-/Uninstaller-Tests.
  Übernommen: explizite Dateien statt ganzer Arbeitskopie installieren, keine Git-
  oder Secret-Dateien in der Laufzeit, Dependency-Prüfung vor Dienstunterbrechung.
- **mediamtxMonitor:** Installer/Uninstaller und Lifecycle-Tests. Übernommen:
  vorhandene fremde Pfade/Dienste als Konflikt behandeln, nicht nebenbei verändern.
- **weitere Produktionsanwendung:** Bootstrap-Installer, systemd- und Prüfskriptstruktur.
  Bestätigt: lokale Python-venv und expliziter Betriebscheck; MediaMTX/Redis und
  andere dortige Abhängigkeiten werden für LiveScore nicht übernommen.

LiveScore verwendet dünne Shell-Einstiege und einen gemeinsamen Python-Installer
mit Standardbibliothek. Das hält Pfadprüfung, Dateiaustausch und Fehlerbehandlung
für Install/Upgrade/Uninstall an einer Stelle. Die venv bleibt an einem stabilen
Laufzeitpfad unter `releases/`; ein `current`-Link vermeidet das nachträgliche
Umschreiben von venv-Shebangs. Es bleibt eine kleine Git-basierte Installation,
keine eigene Paketverwaltung. Systempakete werden als Voraussetzung geprüft und
nicht automatisch aktualisiert; so betrifft ein LiveScore-Upgrade nur LiveScore.
