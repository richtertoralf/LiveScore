# LiveScore

[![Version 0.4.1](https://img.shields.io/badge/version-0.4.1-blue)](VERSION)

LiveScore erfasst Live-Spielstände bei Turnieren und stellt sie für Anzeigetafeln,
Dashboards und Grafikoverlays in TV- und Livestreamproduktionen bereit.
Es unterstützt Begegnungen zwischen zwei Mannschaften oder Einzelpersonen.
Die Bedienung erfolgt im Browser auf Smartphone, Tablet oder Rechner.

**Status:** In Entwicklung – installierbar und mit den unten beschriebenen
Funktionen nutzbar.

Die Anwendung läuft auf einem lokalen Server und funktioniert nach der Installation
auch ohne Internet. Veranstaltungsdaten werden als JSON-Dateien gespeichert;
eine Datenbank ist nicht erforderlich. LiveScore ergänzt die Turnierverwaltung um
die Live-Erfassung, übernimmt aber keine Tabellenberechnung oder automatische
Ermittlung von Finalpaarungen.

## Funktionen

- Veranstaltungen, Wettkampfflächen (Play Areas), Teilnehmer, Referees und Spielpläne
  im Browser anlegen und bearbeiten; native LiveScore-JSON-Dateien importieren und exportieren.
- Veranstaltungsangaben, Teilnehmer und Spielplan als Excel-Arbeitsmappe oder CSV-Datei
  herunterladen, bearbeiten und wieder einlesen, mit Vorschau aller Änderungen vor dem
  Speichern. Die Arbeitsmappe bringt Auswahllisten und eine Druckansicht des Spielplans mit.
- Je nach Profil Gesamtstände oder Punkte je Satz erfassen, gewonnene Sätze manuell
  führen und Eingaben mit **UNDO** korrigieren.
- Paarungen korrigieren, auch nach Spielbeginn durch Zurücksetzen des einzelnen Spiels;
  Links/Rechts zuordnen, Seiten wechseln
  und Ergebnisse bestätigen.
- Sieben fertige Sportprofile – Blindenfußball, Showdown, Boxen, Fußball,
  Handball, Tischtennis und Volleyball – auswählen und im Browser anpassen;
  alle Profiltexte gemeinsam für DE/EN/CS pflegen. Wettkampfdaten werden manuell
  erfasst; Wettkampfregeln wertet LiveScore nicht automatisch aus.
- Mehrere Bediener sehen und bearbeiten gemeinsam denselben aktuellen Spielstand.
- Alle Seiten haben dieselben großen Bedienelemente für die Bedienung mit dem Finger,
  vom Smartphone bis zum 4K-Bildschirm. Spielende, Abschnittswechsel, Wiederöffnen und
  Zurücksetzen werden direkt in der Spielkachel bestätigt.
- Hinterlegte Paarungen direkt aus der Vorschau starten. Unter **Kommentatoren**
  stehen aktueller Kampf, nächste Paarung und der freigegebene Spielplan lesend bereit.
- Oberfläche auf Englisch, Deutsch und Tschechisch; getrennte Zugänge für
  Administration und Bedienung. Der Bediener bereitet eine Veranstaltung selbst vor
  und führt sie durch; die Pflege der Profilbibliothek und der Zugänge bleibt beim Admin.

Pro Instanz sind **eine Veranstaltung und ein Spiel gleichzeitig aktiv**.
Scores bleiben beim Seitenwechsel immer ihrem Teilnehmer zugeordnet.

## Installation und Start

Voraussetzungen: **Python 3.12 oder neuer**, `venv`, `pip` und Git.
Für die Installation werden GitHub und PyPI benötigt.

### Linux als Dienst

Auf Linux mit systemd:

```sh
git clone https://github.com/richtertoralf/LiveScore.git
cd LiveScore
sudo ./install.sh
systemctl status livescore
```

Der Dienst startet nach der Installation und beim Booten automatisch.
Unter **http://localhost:8730/** ist die Oberfläche erreichbar. Von anderen
Geräten im lokalen Netz die Adresse des LiveScore-Servers statt `localhost` verwenden.
Host und Port sind konfigurierbar.

### Manuell starten

Unter Linux im geklonten Repository:

```sh
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python -m livescore
```

Der Server läuft im Vordergrund. Für Windows, Konfiguration, Updates und Backups
siehe [Installation und Betrieb](docs/INSTALLATION.md).

### Erste Anmeldung und sichere Einrichtung

Es gibt kein festes Startpasswort. Der Installer legt die Konten **admin**
(Administration) und **operator** (Bedienung) mit je einem Zufallspasswort an
und zeigt beide einmal an. Beim manuellen Start im Checkout die Konten vorher
anlegen:

```sh
.venv/bin/python -m livescore.auth create-accounts --file config/auth.yml
```

Ohne Kontendatei läuft LiveScore, aber die Anmeldung ist gesperrt; die
Live-Daten bleiben lesbar. Passwörter ändert der Admin unter `/users`
(Vorgabe 5 bis 1024 Zeichen, einstellbar in `livescore.yml`). Für einen Zugang aus dem Internet zusätzlich HTTPS
einrichten.

Passwörter liegen als Hashwerte in `/etc/livescore/auth.yml`; Wiederherstellung
und HTTPS beschreibt [Installation und Betrieb](docs/INSTALLATION.md#benutzer-und-passwörter).

## Konfiguration

| Was | Linux-Dienst | Checkout | Ändern |
|---|---|---|---|
| Serverkonfiguration: Adresse, Port, Datenverzeichnis, Anmeldung | `/etc/livescore/livescore.yml` | `config/livescore.yml` | Datei bearbeiten, danach `sudo systemctl restart livescore` |
| Passwörter (Hashes) | `/etc/livescore/auth.yml` | `config/auth.yml` | unter `/users` oder mit `sudo livescore --reset-admin-password`; nicht von Hand |
| Veranstaltung, Sportprofil, Teilnehmer, Spiele | `/var/lib/livescore/data/` | `data/` | in der Weboberfläche, wirkt sofort |

Prüfen: `livescore --status` zeigt die Pfade, lädt `livescore.yml` mit dem
Parser des Servers und endet mit Exitcode 2, wenn sie ungültig ist. Upgrades
ersetzen keine Konfiguration; die Deinstallation behält sie.

Alle Einstellungen mit zulässigen Werten, Standardwerten, Wirksamkeit und Rechten:
[Konfiguration](docs/INSTALLATION.md#konfiguration).

## Verwendung

1. Unter **Veranstaltungen** eine Veranstaltung anlegen, als Bediener oder Admin: zuerst das
   Sportprofil wählen, etwa eines der sieben Standardprofile, dann Name und Datum.
   Alternativ eine LiveScore-JSON-Datei importieren; anschließend **Auswählen** und
   **Einrichten**.
2. Die **Einrichtung** führt in acht nummerierten Schritten von Sportprofil und
   Arbeitsmappe über Veranstaltung, Play Areas, Referees und Teilnehmer bis zum
   Spielplan und zeigt bei jedem den Stand; Schritt 8 nennt, was der Bedienung noch
   fehlt, und führt zur Bedienung. Mit dem Boxprofil sagen die Seiten „Kampf“, „Ring“
   und „Kampfrichter“. Eine ausgefüllte Excel-Arbeitsmappe
   richtet die Veranstaltung samt Play Areas und Officials in einem Schritt ein;
   einzelne Einträge lassen sich danach von Hand ergänzen oder korrigieren.
3. In der **Bedienung** ein Spiel auswählen, die Paarung bestätigen oder korrigieren
   und Links/Rechts im Programmbild festlegen.
4. Wettkampf starten und die vorgesehenen Punkte, Satzgewinne oder Zähler erfassen;
   bei Bedarf **UNDO** oder **Seitenwechsel**
   nutzen. Zwischen Abschnitten eine Abschnittspause setzen und den nächsten Abschnitt starten.
5. Mit **Spiel Ende** den Endstand prüfen und **Ergebnis bestätigen**.
   Danach das nächste Spiel auswählen.

Zum Ausprobieren liegt der Spielplan des Blindenfußballturniers Prag 2026 als
[Beispieldatei](examples/prague-2026.json) bei. Eine frische Linux-Dienstinstallation
wählt diese Veranstaltung bereits aus; beim manuellen Start wird sie über
**Veranstaltungen → JSON importieren** geladen. Sie enthält vorbereitete Spiele,
keine tatsächlichen Turnierergebnisse.

Details zu Abschnitten, Zählern, Ergebniskorrekturen und Importen stehen in der
[Bedienungsanleitung](docs/OPERATOR.md).

## Live-Daten für andere Anwendungen

Der öffentliche Endpunkt **`GET /api/v1/live`** liefert den aktuellen Spielzustand
als JSON mit Teilnehmern, Scores und den bereits zugeordneten Seiten `left` und
`right` sowie Veranstaltungsname, Sportart, Veranstalter, Ort, Datum, Beginn,
Zeitzone und Logo-Verweise. Das Profil
kennzeichnet, welche Daten vorgesehen sind; Abschnittspunkte, Satzgewinne,
Pausen und feste Teilnehmerrollen sind eindeutig unterscheidbar.

```sh
curl --fail http://localhost:8730/api/v1/live
```

Andere Anwendungen können die URL beispielsweise einmal pro Sekunde abfragen;
eine Anmeldung ist für diesen Endpunkt nicht nötig. LiveScore stellt die Daten
bereit, die Darstellung übernimmt die jeweilige Anwendung.
[API-Dokumentation und Beispielantwort](docs/API.md).

**`GET /api/v1/schedule`** liefert nach Freigabe den Spielplan aller Sportarten mit
Paarungen, Kampf- bzw. Spielnummern, öffentlichen Profilfeldern und bestätigten
Ergebnissen. Beide Endpunkte sind ohne Anmeldung lesbar; nicht öffentliche Werte wie
das Geburtsdatum erscheinen dort nie.

Installationen vor Version 0.2.2 erhalten mit dem Upgrade diese Live-API;
angeschlossene Anwendungen müssen dann gegebenenfalls angepasst werden.

## Verwaltung unter Linux

| Befehl | Zweck |
|---|---|
| `livescore --version` | installierte Version mit Commit |
| `livescore --status` | Version, Dienst, Erreichbarkeit und laufender Stand der Weboberfläche, Anmeldezustand, Upgrade-Sicherungen, alle Adressen mit Schnittstelle, Pfade von Konfiguration und Daten; ohne root |
| `sudo livescore --check [DATEI]` | Konfiguration und Veranstaltungsdaten lesend prüfen |
| `livescore --help` | alle Befehle |
| `sudo livescore --upgrade` | auf den aktuellen Stand des installierten Branches auf GitHub aktualisieren, in der Regel `main` |
| `sudo livescore --upgrade --source PFAD` | aus einem lokalen Checkout aktualisieren |
| `sudo livescore --uninstall` | Programm entfernen; Konfiguration, Zugänge, Veranstaltungsdaten und Backups bleiben |
| `sudo livescore --uninstall --purge` | zusätzlich Konfiguration, Zugänge, Veranstaltungsdaten und Backups löschen, nach Rückfrage oder mit `--yes` |

Details: [Installation und Betrieb](docs/INSTALLATION.md).

## Weiterführende Informationen

- [Installation und Betrieb](docs/INSTALLATION.md): Windows-Start, Konfiguration,
  Passwörter, HTTPS, Upgrade, Backup und Deinstallation.
- [Bedienungsanleitung](docs/OPERATOR.md): Vorbereitung und Einsatz am Wettkampftag.
- [Sportprofile](docs/SPORT_PROFILES.md): Standardprofile, Erfassungsmodi und fachliche Grundlagen.
- [API](docs/API.md): Datenfelder, Endpunkte und Zugriffsschutz.
- [Datenmodell](docs/DATA_MODEL.md): JSON-Format, Sportprofile und Persistenz.
- [Entwicklung](docs/DEVELOPMENT.md): Codeaufbau, Tests und offene Produktentscheidungen.

LiveScore steht unter der [Apache-2.0-Lizenz](LICENSE).

## Mitmachen

Fehler, Wünsche und Erfahrungen vom Turnier bitte als
[Issue auf GitHub](https://github.com/richtertoralf/LiveScore/issues) melden. Neue
Sportprofile und Übersetzungen sind ebenso willkommen wie Code; den Einstieg
beschreibt [Entwicklung](docs/DEVELOPMENT.md).

## RICHTER.PROJECTS

**Möglichkeiten schaffen.** LiveScore gehört zu RICHTER.PROJECTS. Turniere können
damit ihre Spielstände ohne eigene Datenbank und ohne Internet live erfassen und an
Anzeigetafeln, Grafikoverlays und Livestreams weitergeben – bedient im Browser,
von einem oder mehreren Geräten gleichzeitig.
