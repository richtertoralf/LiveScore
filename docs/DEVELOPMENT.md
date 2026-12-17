# Entwicklung und Tests

## Aufbau

LiveScore verwendet Python, FastAPI und Uvicorn mit einem einzelnen Worker.
Die Oberfläche besteht aus lokal ausgeliefertem HTML, CSS und JavaScript ohne
Build-Schritt. Ein zentraler Serverzustand wird als JSON gespeichert;
Browser erhalten vollständige Snapshots über WebSocket.

| Bereich | Aufgabe |
|---|---|
| `livescore/models.py` | Datenmodelle, Validierung und Invarianten |
| `livescore/service.py` | Spielaktionen, Zustandsübergänge und Live-Projektion |
| `livescore/catalog.py` | Veranstaltungen, Auswahl, Import/Export und Migration |
| `livescore/csv_import.py` | CSV-Listen für Teilnehmer und Spielplan: Vorlage, Prüfung, Übernahme |
| `livescore/xlsx_import.py` | XLSX-Arbeitsmappe: dieselben Listen als Blätter, Druckansicht, Prüfung über `csv_import` |
| `livescore/profiles.py`, `static/profiles.js` | Profilbibliothek, Sprachpflege und Anzeigevokabular |
| `livescore/storage.py` | atomare JSON-Speicherung und Prozesssperre |
| `livescore/app.py` | HTTP-Endpunkte, WebSocket und statische Seiten |
| `livescore/auth*.py`, `recovery.py` | Login, Rechte, Passwörter und Auth-Reload |
| `livescore/config.py`, `__main__.py` | Serverkonfiguration und Start |
| `static/` | Browseroberfläche; Übersetzungen in `i18n.js` |
| `tools/deploy.py`, Shell-Einstiege | Installation, Upgrade und Deinstallation |
| `tools/check.sh` | Prüfbefehl: alle Unit-Tests |
| `tools/xlsx_examples.py` | erzeugt die Beispiel-Arbeitsmappen unter `examples/xlsx/` |

Die [Arbeitsregeln](../AGENTS.md) gelten für Änderungen. Fachliche Details stehen
im [Datenmodell](DATA_MODEL.md), API-Verträge und Revisionsprüfungen in der [API](API.md).
Start und Serverkonfiguration: [Installation und Betrieb](INSTALLATION.md).

## Unit-Tests

Im Checkout mit eingerichteter `.venv`:

```sh
.venv/bin/python -m pip install -r requirements-dev.txt
.venv/bin/python -m unittest discover -s tests -v
```

Ein vollständiger Lauf, auch in einer frischen Kopie ohne `.venv`:

```sh
tools/check.sh
```

Die Tests laufen immer mit `.venv/bin/python`, weil Status- und Deployment-Tests die
`.venv` des Repositorys verwenden. Fehlt sie, legt das Skript sie mit `$PYTHON`
(Standard `python3`) an und installiert `requirements-dev.txt`; dafür wird PyPI
benötigt. Eine vorhandene `.venv` bleibt unverändert. Weitere Argumente gehen an
`unittest`. Browser- und Betriebsprüfungen gehören nicht dazu.

Die Tests prüfen unter anderem Speicherung und Wiederherstellung, erlaubte
Spielaktionen, Score-Undo, die 2:1-Seitenwechsel-Invariante, Import/Export,
Counter und Abschnitte, Auth, Request-Deduplizierung und API-Antworten.
Dokumentationstests prüfen alle sechs vollständigen Live-Beispiele, den
Score-Request und das Spielplan-Beispiel aus `docs/API.md` mit echten API-Aufrufen.
Das Spielplan-Beispiel entsteht aus `examples/boxen-beispiel-2026.json`, einer
synthetischen Boxveranstaltung ohne reale Personen; sie eignet sich auch für Proben.
`tests/test_csv_import.py` liest die synthetischen Listen unter `examples/csv/` für
Boxen und Blindenfußball ein und prüft Zeilenfehler, Wiederimport, Vorlagen, Rechte,
die Sperre während eines laufenden Spiels und die Prag-Datei. Echte Melde- oder
Teilnehmerlisten gehören nicht ins Repository; sie werden nur lokal geprüft.
`tests/test_xlsx_import.py` prüft die Arbeitsmappe: Rundlauf für Boxen, Blindenfußball
(Prag-Daten mit synthetischen Referees) und Showdown, leere Vorlagen in drei Sprachen,
Zelltypen aus Tabellenprogrammen, Fehlerorte, Namenskorrektur bei unverändertem
Spielplan, nicht gelesene Blätter, Ablehnung von Makros und übergroßen Blättern, Schutz
laufender Spiele, Rechte und die Beispiele unter `examples/xlsx/`. Vorschau und Übernahme
lesen die Mappe außerhalb des Event-Loops und vor dem Lock (#69); ein Test hält das Lesen
an und prüft, dass `GET /api/v1/live` währenddessen antwortet. Nach einer Änderung
an `livescore/xlsx_import.py` erzeugt `.venv/bin/python -m tools.xlsx_examples` die
Beispiele neu.

`tests/test_ui_standard.py` sichert den UI-Standard aller Seiten: `static/ui-tokens.css`
ist die unveränderte gemeinsame Token-Datei in Version 1.1, geprüft über ihre
SHA-256-Prüfsumme. Eine neue Version der Token-Datei wird unverändert übernommen und
Version und Prüfsumme im Test im selben Commit nachgeführt. Jede Seite lädt die
Token-Datei vor `static/style.css`, setzt `data-density` (Bedienung `compact` ohne
`data-mode`, also dunkel; alle anderen `data-mode="light"` und `comfortable`) und liest
die gespeicherte Hell/Dunkel-Wahl (`rp-mode`) vor dem ersten Zeichnen. `static/mode.js`
schaltet nur im Browser um, ohne Serverzustand und ohne `prefers-color-scheme`.
Farbtest: In `static/style.css` stehen Farbwerte nur im Block „Fachfarben“ am Anfang
(Ecken rot/blau, Abdunklung hinter Dialogen); alle übrigen Farben stehen direkt als
`--rp-…`-Token, ohne eigene Hilfsvariablen. Skripte und HTML setzen keine Farben, Radien kommen aus
`--rp-radius`, Schatten gibt es nicht. Der Test prüft außerdem, dass alle Seiten mit
Kopfband dieselben Seiten in derselben Reihenfolge verlinken und die eigene Seite ohne
Link markieren.

Größensystem (#79): Alle sechs Seiten verwenden die geprobten Werte der Bedienung, weil
am Ring jede Seite mit dem Finger bedient wird. Sie gelten unabhängig von der
Dichteangabe:
- Grundschrift 16 px; große Bildschirme vergrößern über die Grundschrift (24 px ab
  2400 px, 30 px ab 3200 px Breite).
- Schaltflächen und Felder 50 px; Listeneinträge und Nebenaktionen 44 px.
- Kacheln innen 18 px, ab 650 px Breite 28 px.
- Benannte Ausnahme: die Wertungsknöpfe der Spielkachel mit 76 bzw. 64 px.

`style.css` enthält keine Regeln nur für eine Dichte. Zustände zeichnet ein Baustein
„Punkt und Wort“ für Spielzustand, Schrittstand und Verbindung. Rückfragen sind Dialoge
der Seite, nie `confirm()` des Browsers; `tests/test_ui_standard.py` prüft beides.
In der Bedienung sind die Bestätigungen ein zweiter Schritt in der Spielkachel (#73):
Die geschlossenen `<dialog>`-Elemente warten außerhalb der Seite; zum Bestätigen hängt
`live.js` eines in `#current-match`, öffnet es ohne Modalität und legt es mit
`position:absolute; inset:0` deckungsgleich über die Kachel. Der Neuaufbau der Kachel
übernimmt eine offene Bestätigung samt Eingaben und Fokus. Zurücksetzen verlangt die Phrase RESET,
sobald Werte verloren gehen; in BEREIT ist nichts erfasst, dort entfällt sie.
Entscheidung je Bestätigung: Einen zweiten Schritt braucht, was sich nicht sofort und
folgenlos zurücknehmen lässt. Das trifft auf alle vier zu:
- **Spielende:** wirkt sofort auf Live-Ausgabe und Kommentatorenansicht und erfasst das Ergebnis.
- **Nächster Abschnitt:** lässt sich nicht zurückschalten.
- **Wiederöffnen:** verwirft das bestätigte Ergebnis; die Fläche sagt das.
- **Zurücksetzen:** löscht die erfassten Werte, ohne Undo; deshalb zusätzlich die Phrase.
`tests/browser_layout_smoke.py` prüft dazu
Zustandswörter, Kopfband und den Wechsel Hell/Dunkel über mehrere Seiten sowie in
allen Auflösungen, dass jede Bestätigung innerhalb der Kachel liegt, die Kachel ihre
Größe behält und Zurück und Bestätigen ohne Scrollen sichtbar sind.

## Browser- und Betriebsprüfungen

```sh
.venv/bin/python -m playwright install chromium
.venv/bin/python tests/browser_smoke.py
.venv/bin/python tests/browser_auth_smoke.py
.venv/bin/python tests/browser_sections_smoke.py
.venv/bin/python tests/browser_profiles_smoke.py
.venv/bin/python tests/browser_standard_profiles_smoke.py
.venv/bin/python tests/browser_reset_smoke.py
.venv/bin/python tests/browser_schedule_smoke.py
.venv/bin/python tests/browser_csv_smoke.py
.venv/bin/python tests/browser_layout_smoke.py
.venv/bin/python tests/browser_operator_smoke.py
.venv/bin/python tests/deployment_smoke.py
.venv/bin/python tests/auth_recovery_smoke.py
```

Für Browser-Smokes kann ein vorhandener Browser mit `--chromium /pfad/zu/chrome`
angegeben werden. Der fachliche Browsertest benötigt außerdem `curl`.
Die Prüfungen verwenden eigene Datenverzeichnisse und Loopback-Server;
Logs, Browserprofile und Screenshots liegen unter `.test-artifacts/`.
Produktive Event-Dateien werden nicht verwendet.

Browser-Smokes prüfen mobile Ansichten, mehrere Bediener, Offline/Reconnect,
Imports, Endstandbestätigung, Sprachen und Zugriffsrechte. Deployment-Smokes
erstellen echte venvs und prüfen Installation, das CLI-Upgrade von der veröffentlichten
0.2.1 auf den Stand des Checkouts, wiederholte Upgrades, automatische Standardprofile und
Datenerhalt sowie Deinstallation. Details zur [isolierten Verifikation](INSTALLATION.md#isolierte-verifikation).
Der Recovery-Smoke prüft Passwortänderung mit echtem SIGHUP und weiterlaufenden
Live-Daten; sein systemctl-Stub kontaktiert keine Hostdienste.

`browser_sections_smoke.py` prüft neun Profilvarianten in EN/DE/CS mit zwei Browsern:
zwei Halbzeiten, drei Runden, fünf Sätze, eigene Begriffe, mehr als zwei Halbzeiten,
einen einzelnen Abschnitt und kein Profil. Geprüft werden Abschnittspausen,
Korrektur, Dialogabbruch, konkurrierende Änderungen und direktes Wiederöffnen.

`browser_profiles_smoke.py` prüft die vollständige GUI-Pflege ohne aktive Veranstaltung
(Hinweis mit Weg zu den Veranstaltungen, Profilbibliothek zugeklappt),
Speicherkonflikte zwischen Admins, alle Sprachfelder und Operatorrechte mit gesperrten,
mit „nur Admin“ begründeten Bedienelementen, Übernahme einer
Veranstaltungskopie, unabhängige Bibliotheksänderungen, Counterhistorien und Export.

`browser_schedule_smoke.py` importiert die synthetische Boxveranstaltung und prüft in
der Konfiguration Verein, Profilfelder, Kampfnummer, Wiegegewicht und Funktionen der
Officials, die Freigabe des Alters im Veranstaltungsprofil sowie Ergebniserfassung
und -korrektur auf einem 390 px breiten Bildschirm gegen den öffentlichen Spielplan
und die Live-Antwort. Die anschließende Generalprobe mit 22 synthetischen Kämpfen
und 44 Teilnehmern prüft Schnellstart, Rundenwechsel, Abbruch, spätere
Ergebnisbestätigung, Paarungsänderung, Reihenfolge, Wiegegewicht, einen geplanten
Ausfall und die getrennte Kommentatorenansicht. Danach prüft der Test mit einem
Turnier ohne Sportprofil, dass Formular, CSV und JSON dieselben Veranstaltungsangaben
liefern und Korrekturen über Formular und CSV beide Leseantworten erreichen.

`browser_csv_smoke.py` legt zuerst als Admin eine Veranstaltung an, die ohne gewähltes
Sportprofil nicht entsteht; das Sportprofil ist das erste Formularfeld, weitere Angaben
sind zugeklappt. Nach **Auswählen** führt **Einrichten** in die Einrichtung, deren leere
Schritte die Handlung nennen. Der Test richtet die Veranstaltung allein aus einer
Arbeitsmappe ein: Veranstaltungsangaben, Teilnehmer, Spielplan sowie neue Play Area und
Officials, die die Vorschau hervorhebt; danach zeigen die Schritte den Stand mit Zahl.
Danach liest er eine korrigierte Mappe mit
aktuellem Stand wieder ein. Anschließend meldet er zwei Operatoren ohne Admin-Zugang an. Auf einem 390 px
breiten Bildschirm öffnet einer die Einrichtung über die Kopfzeile, lädt die Vorlage,
importiert Teilnehmer und Kampfplan nach der Vorschau und sieht Zeilenfehler und den
Hinweis auf eine Datei ohne UTF-8. Während der zweite Operator Kampf 1 bedient, korrigiert er
andere Teilnehmer und liest den Kampfplan erneut ein. Danach lädt er die Arbeitsmappe mit
aktuellem Stand, ändert einen Verein, liest sie nach der Vorschau je Blatt wieder ein und
sieht bei einer Formel im Datenblatt den Fehler mit Blatt und Zelle.

`browser_operator_smoke.py` (#64) meldet sich ausschließlich als Bediener an und beginnt
mit leerem Bestand. Er importiert eine vorbereitete Veranstaltung als neue aus JSON, legt
eine Veranstaltung mit dem Boxprofil an und liest eine Arbeitsmappe ein. Bei einer
Veranstaltung mit älterer Profilkopie behebt er den Importfehler selbst über Schritt 1
(Hinweis auf die neuere Fassung, **Übernehmen**, Mappe erneut einlesen). Die ältere Kopie
hat wie eine aus 0.4.0 kein `match_term`; nach **Übernehmen** heißt der Knopf „Finish bout“,
auf Deutsch „Kampf Ende“. Danach korrigiert
er Paarung und Gewicht, bedient zwei Kämpfe mit Runden und Ergebnis und exportiert die
Veranstaltung. Profilpflege, Ersetzen, Zurücksetzen und Benutzerverwaltung lehnt der Server
ab. Zum Schluss legt er eine zweite Sportart an und wechselt ihr Profil.
`tests/test_profile_apply.py` (#61) sichert die Profilübernahme ohne Datenverlust ab, die
Kampfstatistik mit 0 und fehlenden Werten auf allen Wegen, die festen privaten Felder und
die Regeln für Bediener: kein Profilwechsel während eines Kampfes, nichts wird öffentlicher.

`browser_layout_smoke.py` prüft die Oberflächen in sieben Auflösungen: 390 × 844
hoch und quer, 768 × 1024, 1024 × 768, 1366 × 768, 1920 × 1080 und 3840 × 2160.
Geprüft werden Boxen in vier Zuständen, Blindenfußball mit Score und Teamfouls sowie
Showdown mit Sätzen. Die wesentlichen Bedienknöpfe müssen ohne Scrollen sichtbar
sein, und die längste Meldung der Bedienung muss vollständig in ihr Feld fester Höhe passen. Keine Seite darf horizontal scrollen, und in DE darf kein englischer oder
tschechischer Profiltext erscheinen. Mit `--screenshots VERZEICHNIS` entstehen
Bildschirmfotos je Seite, Zustand und Auflösung. `--report` meldet Abweichungen,
ohne fehlzuschlagen. Bilder unter `docs/bilder/` entstehen nur aus synthetischen Daten,
nie aus der Prag-Datei oder echten Meldelisten.

Unter Windows sind manueller Start und Dateisperren implementiert;
die bisher dokumentierten praktischen Prüfungen erfolgten unter Linux/Chromium.

## Offene Produktentscheidungen

Die folgenden Dokumente beschreiben Entscheidungen beziehungsweise Vorschläge,
keine zusätzlichen implementierten Funktionen:

- [Spieluhr: Entscheidung und Zukunftsthema](issues/issue-match-clock.md)

Die [historische Referenzprüfung](REFERENZEN.md) dokumentiert Projektmuster und
die damalige Portwahl; sie ist keine Betriebsvoraussetzung.

Die umgesetzte [Einzelspielkorrektur](issues/issue-match-reset.md) ist mit
`browser_reset_smoke.py` prüfbar: zwei echte Operator-Logins, DE/EN/CS, Box-/Showdown-
Profile und kein Profil, Zurücksetzen von vorbereiteten, laufenden und beendeten
Spielen, Abschnittspausen, Dialogkonflikte, neue Paarung, Undo, Datenerhalt und Neustart.

Die umgesetzte Entscheidung zu [Abschnittspausen und Wiederöffnen](issues/issue-remove-pause.md)
beschreibt auch die Kompatibilitätsauswirkungen für ältere API-Clients.

Verifikation von 0.3.0 (12.12.2026, `main` `412a75d`): **245 Unit-Tests bestanden**,
in frischen Arbeitskopien unter Ubuntu 24.04 mit Python 3.12 und unter Ubuntu 26.04
mit Python 3.14. Unter Ubuntu 24.04 bestanden außerdem alle Browser-Smokes, und zwar
für Bedienung, Rechte, Abschnitte, Profilverwaltung, Standardprofile,
Einzelspielkorrektur, Spielplan und CSV-Import. Sie liefen mobil und mit mehreren
Bedienern in DE/EN/CS.

Der Deployment-Smoke prüfte isoliert mit venv/PyPI das echte CLI-Upgrade von der
veröffentlichten 0.2.1 auf 0.3.0, ein wiederholtes Upgrade, `livescore --check`,
`livescore --uninstall`, den Abbruch von `--purge` ohne Terminal und eine
Neuinstallation. Veranstaltungs-, Konfigurations- und Auth-Dateien blieben
bytegleich. Angepasste, eigene und bewusst gelöschte Bibliotheksprofile blieben
erhalten. Der Recovery-Smoke bestand ebenfalls.

In einem frischen Ubuntu-26.04-Container mit systemd (Python 3.14) lief eine echte
Installation aus dem Klon von GitHub/main:

- Dienstkonto, Dienststart und Live-API ohne Anmeldung.
- `--status` und `--check` mit und ohne root.
- Upgrade aus dem Branch der Installation mit „bereits aktuell“ sowie Abbruch bei
  einem Branch, den es auf GitHub nicht gibt.
- Vier Upgrades mit höchstens drei Sicherungen.
- `--uninstall --purge` ohne und mit `--yes`, einschließlich Entfernen des
  Dienstkontos.

Die Ende-zu-Ende-Probe mit der externen Grafik lief am 12.12.2026 an `8c24f32`
(PR #36) und war für LiveScore ohne Befund: Spielplan ohne Auswahl, Wahl zweier
Kämpfe, Vorbereiten, Start, Ende mit bestätigtem Ergebnis und dessen Korrektur über
`POST /api/v1/live/result`. Die Grafik übernahm jede Änderung nach 0,4 bis 0,9 s bei
einem Abruf je Sekunde. `GET /api/v1/live` und `GET /api/v1/schedule` sind seit
diesem Stand unverändert.

Browser-Smokes unter Ubuntu 26.04 sowie native Windows-Prüfungen sind nicht Teil
dieser Verifikation.

Veröffentlicht ist 0.3.0 als `v0.3.0` auf `7a970ec`; gegenüber `412a75d` kam nur
Dokumentation hinzu.

Verifikation von 0.3.1 (12.12.2026, `main` `4844335`): **249 Unit-Tests bestanden**,
in frischen Arbeitskopien unter Ubuntu 24.04 mit Python 3.12 und unter Ubuntu 26.04
mit Python 3.14. Unter Ubuntu 24.04 bestanden außerdem der Deployment-Smoke und der
Browser-Smoke der Anmeldung. Der Deployment-Smoke prüfte das Upgrade von 0.2.1; der
installierte Server meldete denselben Commit wie seine Buildinformation. Die
Fußzeile mit Commit und Branch wurde in Chromium geprüft.

In einem frischen Ubuntu-26.04-Container mit systemd lief eine echte Installation aus
dem Klon von GitHub/main:

- `--status` mit laufendem Stand und allen Adressen samt Schnittstelle.
- `GET /api/version` mit Commit und Branch.
- `--check` und ein Upgrade mit „bereits aktuell“.
- Vier Upgrades mit höchstens drei Sicherungen; danach meldete der Dienst den neuen
  Commit.
- `--uninstall --purge` ohne und mit `--yes`.

In einem frischen Ubuntu-24.04-Container lief der Weg einer bestehenden Installation:

1. 0.2.4 vom Tag `v0.2.4`.
2. Upgrade aus einem Checkout des Tags `v0.3.0`.
3. `--upgrade` ohne Quelle: Der Branch der Installation war unbekannt, daher kam
   `main`.

Veranstaltungsdaten, Konfiguration und Zugänge blieben bytegleich; `--check` meldete
gültig. Wie dokumentiert blieb das Bibliotheksprofil `standard-boxing` aus 0.2.4 ohne
Boxfelder, siehe [Bereitstellung und Datenerhalt](SPORT_PROFILES.md#bereitstellung-und-datenerhalt).

Den Abbruch bei einem Branch, den es auf GitHub nicht gibt, prüfen die Unit-Tests; im
Container lief er diesmal nicht erneut. Browser-Smokes unter Ubuntu 26.04 sowie native
Windows-Prüfungen sind nicht Teil dieser Verifikation.

Veröffentlicht ist 0.3.1 als `v0.3.1` auf `10384d5`; gegenüber `4844335` kam nur
Dokumentation hinzu. Danach lief in einem frischen Ubuntu-24.04-Container der direkte
Weg 0.2.4 → `v0.3.1`, wie er für eine bestehende 0.2.4-Installation vorgesehen ist:

1. 0.2.4 vom Tag `v0.2.4`.
2. Upgrade aus einem Checkout des Tags `v0.3.1`; `--status` meldete
   „läuft 0.3.1 (10384d5, branch unbekannt)“, `--check` gültig.
3. `--upgrade` ohne Quelle: Der Branch der Installation war unbekannt, daher kam
   `main` mit demselben Stand; es wurde nichts neu installiert.

Veranstaltungsdaten, Konfiguration und Zugänge blieben bytegleich; `standard-boxing`
blieb wie dokumentiert ohne Boxfelder.

Verifikation von 0.4.0 (16.12.2026, `main` `3ff3d6d` nach PR #82; der Release-PR ändert
nur Versionsnummer und Dokumentation):

- `verify-pr --platform all`: **291 Unit-Tests bestanden** in frischen Arbeitskopien
  unter Ubuntu 24.04 mit Python 3.12.3 und unter Ubuntu 26.04 mit Python 3.14.4.
- Alle zehn Browser-Smokes unter Ubuntu 24.04 mit Chromium, darunter
  `browser_operator_smoke.py` (ganzer Ablauf nur mit dem Bedienerkonto) und
  `browser_layout_smoke.py` (sieben Auflösungen bis 3840 × 2160).
- `tests/deployment_smoke.py`: Installation von 0.2.1 und wiederholtes Upgrade mit der
  echten CLI.
- Upgrade wie auf dem Einsatzrechner in einem frischen Ubuntu-26.04-Container mit
  systemd: 0.3.1 an `3fb860a` installiert, aktive Veranstaltung mit älterer
  Boxen-Profilkopie ohne Felder, dann `livescore --upgrade --source` auf `c4ff4b8`
  (bis `3ff3d6d` kam nur eine Änderung am Bediener-Smoke hinzu).
  - `--status` und `/api/version` meldeten den neuen Commit; `--check` gültig.
  - Veranstaltungsdatei, `auth.yml` und `livescore.yml` blieben bytegleich.
  - `/api/v1/live` war bis auf `source` (neue Instanz) gleich.
  - Die Bibliothek enthielt `standard-boxing` mit 25 Feldern, 8 Siegarten und
    2 Funktionen.
- Die echte Arbeitsmappe des Einsatzes wurde lokal gelesen, nicht veröffentlicht. Alle
  22 Kämpfe sind als Platzhalterzeit gekennzeichnet.

Browser-Smokes unter Ubuntu 26.04 sowie native Windows-Prüfungen sind nicht Teil dieser
Verifikation. Ob die Einrichtung für einen Helfer nach kurzer Einweisung reicht, zeigt
der Helfertest in #33.

Verifikation von 0.4.1 (17.12.2026, `main` `7b0d0e8` nach PR #89; der Release-PR ändert
nur Versionsnummer und Dokumentation):

- `verify-pr --platform all` je PR (#84, #86, #87, #88, #89): zuletzt **296 Unit-Tests
  bestanden** in frischen Arbeitskopien unter Ubuntu 24.04 mit Python 3.12.3 und unter
  Ubuntu 26.04 mit Python 3.14.4.
- Alle zehn Browser-Smokes unter Ubuntu 24.04 mit Chromium auf `07a1536`, dem Baum von
  `main` nach #87; `browser_reset_smoke.py` mit der Korrektur aus #89 erneut. Der
  Layout-Smoke prüft in sieben Auflösungen auch die Bestätigungen in der Spielkachel.
- Größensystem (#79): Die Bedienung blieb in 42 Messungen (6 Zustände, 7 Auflösungen)
  und in einer unabhängigen Messung mit 187 Vergleichen bildgleich zu 0.4.0.
- `tests/deployment_smoke.py`: Installation von 0.2.1 und wiederholtes Upgrade mit der
  echten CLI, auf `9b689be` (#87 vor dem Review zusammen mit #88).
- Upgrade wie auf dem Einsatzrechner in einem frischen Ubuntu-26.04-Container mit
  systemd: 0.4.0 an `v0.4.0` installiert, aktive Veranstaltung mit laufendem Boxkampf in
  Runde 2, dann `livescore --upgrade --source` auf `9b689be`.
  - `--status` und `/api/version` meldeten den neuen Commit; `--check` gültig.
  - Veranstaltungsdatei, `auth.yml`, `livescore.yml` und Profilbibliothek blieben bytegleich.
  - `/api/v1/live` war bis auf `source` (neue Instanz) gleich; der Kampf lief in Runde 2 weiter.
  - Die Bibliothek behielt wie dokumentiert ihre Texte (`standard-boxing` weiter „Round break“).

Browser-Smokes unter Ubuntu 26.04 sowie native Windows-Prüfungen sind nicht Teil dieser
Verifikation.

Verifikation von 0.4.2 (17.12.2026, `main` `70504e4` nach PR #94; der Release-PR ändert
nur Versionsnummer und Dokumentation):

- `verify-pr --platform all` je PR (#92, #93, #94): **299 Unit-Tests bestanden** in frischen
  Arbeitskopien unter Ubuntu 24.04 mit Python 3.12.3 und unter Ubuntu 26.04 mit Python 3.14.4.
- Alle zehn Browser-Smokes unter Ubuntu 24.04 mit Chromium auf `de53417`, dem Baum von
  `main` nach #92. `browser_operator_smoke.py` geht nur mit dem Bedienerkonto bis Schritt 8,
  gibt den Kampfplan frei und prüft die Wortwahl „Kampf“ auf Deutsch und Englisch.
  `browser_standard_profiles_smoke.py`, `browser_sections_smoke.py` und `browser_csv_smoke.py`
  zusätzlich auf dem Stand von #93. `browser_sections_smoke.py` scheiterte dort einmal an einem
  Wettlauf in der Probe: Eine neue Revision schließt die offene Bestätigung absichtlich.
  Zwei Wiederholungen bestanden.
- `tests/deployment_smoke.py`: Installation von 0.2.1 und wiederholtes Upgrade mit der echten
  CLI, auf `697201c` (Baum von `main` nach #94).
- Upgrade wie auf dem Einsatzrechner in einem frischen Ubuntu-26.04-Container mit systemd:
  0.4.1 an `v0.4.1` installiert, aktive Boxveranstaltung ohne `match_term` mit laufendem Kampf in
  Runde 2, dann `livescore --upgrade --source` auf `70504e4`.
  - `--version` und `/api/version` meldeten den neuen Commit; `--check` gültig.
  - Veranstaltungsdateien, `active-event.json`, `auth.yml` und `livescore.yml` blieben bytegleich.
  - `/api/v1/live` änderte sich nur um `sport_profile.match_term: "match"` und `source`; der
    Kampf lief in Runde 2 weiter.
  - In der Profilbibliothek erhielt `standard-boxing` einmal `bout`, `standard-table-tennis` die
    Funktionen `referee` und `assistant_umpire`. Die Upgrade-Sicherung enthält Bibliothek,
    Veranstaltung und `auth.yml` im Stand vor dem Upgrade.
- 0.4.1 lehnt eine vom neuen Stand gespeicherte Veranstaltung ab (`extra_forbidden` an
  `match_term`); der Rückweg ist in [DATA_MODEL.md](DATA_MODEL.md#dateien-und-migration) beschrieben.
- Die externe Grafik prüfte `81bbfee` mit ihrem echten Leser: Kampfwechsel mit
  `match_term` „match“ und „bout“ ohne Abweichung.

Browser-Smokes unter Ubuntu 26.04 sowie native Windows-Prüfungen sind nicht Teil dieser
Verifikation. Ob die Einrichtung für einen Helfer nach kurzer Einweisung reicht, zeigt
der Helfertest in #33.
