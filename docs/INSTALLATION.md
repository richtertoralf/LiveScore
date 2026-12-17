# Installation und Betrieb

Die Linux-Installation trennt Programm, Konfiguration und Veranstaltungsdaten.
Unterstützt wird Linux mit systemd und Python >= 3.12, insbesondere Ubuntu 24.04+
und vergleichbare Distributionen. Die Anwendung selbst bleibt manuell unter
Linux und Windows startbar. Die Installer benötigen Bash, Git, Python mit
`venv`/`pip`, systemd und die üblichen Werkzeuge zur Dienstkontoanlage.

Auf Ubuntu bei fehlenden Voraussetzungen einmal selbst installieren:

```sh
sudo apt-get install git python3 python3-venv
```

Der Installer verändert keine Paketquellen, Firewall, Proxy-Konfiguration oder
fremden Dienste. PyPI-Zugriff ist für die Dependency-Installation erforderlich,
GitHub-Zugriff für Download-Installation und Remote-Upgrades; der laufende
Veranstaltungsbetrieb ist offline möglich. Paketdownload-Fehler vor dem Umschalten
lassen die alte Laufzeit bestehen.

## GitHub-Zugang (öffentliches Repository)

`richtertoralf/LiveScore` ist öffentlich. Download-Installation und Remote-Upgrades
benötigen weder GitHub-Konto noch Token. `livescore --install` klont `main`,
`livescore --upgrade` ohne `--source` den Branch der Installation, jeweils per
HTTPS ohne interaktive Anmeldung. Credential-Helper und Passwortabfragen sind für diesen Download deaktiviert.
Das temporäre Download-Verzeichnis unter `/opt/livescore/.download-*` wird in jedem
Fall entfernt. Bei Git-Fehlern wird der Exitcode gemeldet.

Ältere installierte Stände können noch nach Zugangsdaten fragen. Für das erste
Upgrade dieser Stände einen aktuellen öffentlichen Checkout klonen und darin
`sudo ./upgrade.sh` ausführen. Danach verwendet auch `sudo livescore --upgrade`
den Download ohne Anmeldung.

## Erstinstallation

Aus einem öffentlichen Checkout ohne GitHub-Anmeldung:

```sh
git clone https://github.com/richtertoralf/LiveScore.git
cd LiveScore
sudo ./install.sh
livescore --version
livescore --status
```

`livescore --status` ist rein lesend und braucht kein root. Er zeigt Version,
Commit, Branch und Herkunft, den Zustand von `livescore.service` mit Autostart,
ob die Weboberfläche lokal antwortet und welchen Stand sie ausführt, den Anmeldezustand, Anzahl und Größe der
Upgrade-Sicherungen, die URLs für alle
IPv4-Adressen des Rechners mit dem Namen der Schnittstelle und die Pfade von
Konfiguration und Daten. Dazu gehören die lokale Adresse, VPN, Bridges und
Container-Netze wie Docker oder LXD, denn darüber wird ferngewartet oder aus
Containern auf demselben Rechner zugegriffen. Bei Bindung an eine Adresse
erscheint nur diese, bei Loopback-Bindung nur die lokale. Anmeldezustand: `eingerichtet`, `Startpasswort aktiv
(Konten)`, `gesperrt: <Grund>` oder `abgeschaltet`; ein fehlendes Konto wird mit
`nicht eingerichtet: <Konto>` ergänzt. Bei `auth.enabled: false` warnen
`--status`, `--check` und das Startprotokoll des Dienstes.
Ohne Leserecht auf `/etc/livescore` gelten Standardport 8730 und `0.0.0.0`; der
vollständige Status kommt dann mit `sudo livescore --status`. Exitcode 0: kein
technischer Fehler, auch bei bewusst gestopptem Dienst oder gesperrter
Anmeldung; 1: Dienst fehlgeschlagen, aktiver Dienst antwortet nicht oder keine
Installation; 2: ungültige Konfiguration.

`sudo livescore --check [DATEI]` prüft lesend die installierte `livescore.yml`
oder die angegebene Datei mit denselben Prüfungen wie Server und Upgrade:
Konfiguration, Veranstaltungsdateien, Profilbibliothek und aktive
Veranstaltung. Er zeigt die Pfade von Konfiguration, Daten und Zugangsdaten,
den Anmeldezustand und als Warnung ungültige Längengrenzen
(`auth.password_*`) samt Ersatzwerten. Ein Fehler nennt die betroffene Datei und
das Feld, aber keine Werte daraus. Er ändert keine Datei und startet keinen
Server. Exitcode 0: gültig, auch mit Warnungen oder gesperrter Anmeldung; 1:
Datei fehlt oder ohne Leserecht; 2: ungültige Konfiguration oder Daten. Ohne
root fehlt meist das Leserecht auf `/etc/livescore`.

`livescore --help` listet alle Befehle.

`install.sh` installiert den lokalen Checkout ohne weitere Abfrage. Alternativ lädt
`sudo ./bin/livescore --install` den aktuellen Stand von GitHub/main ohne Anmeldung.

| Pfad | Inhalt |
|---|---|
| `/opt/livescore/releases/<Laufzeit>/` | Programmcode, VERSION, mitgelieferte Prag-Dateien, eigene `.venv` |
| `/opt/livescore/current` | atomar wechselnder Link auf die aktuelle Laufzeit |
| `/usr/local/bin/livescore` | Link zum CLI-Wrapper der aktuellen Laufzeit |
| `/etc/livescore/livescore.yml` | lokale Serverkonfiguration |
| `/etc/livescore/auth.yml` | lokale scrypt-Passworthashes; entsteht beim ersten Serverstart |
| `/var/lib/livescore/data/events/*.json` | einzelne Veranstaltungen |
| `/var/lib/livescore/data/imports/*.json` | gespeicherte Importdateien als Grundlage für „Zurücksetzen“ |
| `/var/lib/livescore/data/active-event.json` | aktive Veranstaltung und Auswahlkennung |
| `/var/lib/livescore/backups/` | Sicherung von Config/Auth und Daten vor jedem tatsächlich ausgeführten Upgrade |
| `/etc/systemd/system/livescore.service` | Systemdienst mit eigenem Konto `livescore` |

Die Betriebsverzeichnisse erhalten `.livescore-managed` als Herkunftsmarkierung.
Unbekannte belegte Installationspfade, fremde CLI-/Unit-Dateien und Symlinks in
Config-/Datenverzeichnissen werden abgewiesen. Das Dienstkonto hat keine Login-Shell.
Der Programmcode gehört root; nur Config/Auth und Laufdaten sind für den Dienst
schreibbar. Die Unit begrenzt Schreibzugriff auf diese Verzeichnisse.

Die Installation liest `imports/prague-2026.json`, validiert das State-Modell
und erzeugt bei fehlenden Veranstaltungsdaten `events/prague-2026.json` sowie
den Auswahlzeiger auf `prague-2026`. Mitgeliefert sind 6 Participants samt Ländern,
6 Referees, 14 Matches mit je 3 Officials, zwei Halbzeiten und der generische
Teamfoul-Counter (Warnung bei 4, Critical/Double Penalty ab 5).
Keine automatische Sportregel-, Tabellen- oder Play-off-Logik.

Vorhandene Eventdateien, Legacy-Dateien, ein leerer gespeicherter Auswahlzeiger
oder unbekannte Dateien verhindern den Seed. Allein liegengebliebene `.lock`-Dateien
sind keine Veranstaltungsdaten. Normale Serverstarts führen keinen Seed aus;
Upgrades ebenfalls nicht. `examples/prague-2026.json` ist dieselbe portable
Veranstaltung für Import/Export und Tests. Der Installer verwendet ausschließlich
die Datei unter `imports/` als Seed-Quelle.

Die Abschlussmeldung nennt Version, URL und Pfade. Standardzugriff:

- Web: `http://HOST:8730/`
- öffentliche Live-API: `http://HOST:8730/api/v1/live`
- öffentlicher Spielplan: `http://HOST:8730/api/v1/schedule`
- öffentliche Version: `http://HOST:8730/api/version`

Die [erste Anmeldung und Passwortverwaltung](#benutzer-und-passwörter) erfolgt
im Browser. EN ist Default, DE und CS sind im Header wählbar.
Version, Commit und Branch des laufenden Programms erscheinen im Footer.

## Manueller Start unter Linux und Windows

Voraussetzung ist Python 3.12 oder neuer mit `venv` und `pip`. Zuerst das
Repository klonen und in dessen Verzeichnis wechseln:

```sh
git clone https://github.com/richtertoralf/LiveScore.git
cd LiveScore
```

Unter Linux:

```sh
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python -m livescore
```

Unter Windows in PowerShell (`py -3 --version` muss mindestens 3.12 anzeigen):

```powershell
py -3 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m livescore
```

Der Server läuft im Vordergrund, ohne einen Dienst zu installieren.
Die Oberfläche liegt unter `http://localhost:8730/`; von anderen Geräten aus
den Servernamen oder seine IP-Adresse verwenden. Ohne vorhandene Daten beginnt
der manuelle Start mit einem leeren Veranstaltungskatalog. Die Prag-Datei kann
über `/events` importiert und anschließend ausgewählt werden.

## Konfiguration

### 1. Überblick

LiveScore kennt drei Arten von Einstellungen:

| Art | Inhalt | Gilt | Ändert |
|---|---|---|---|
| Serverkonfiguration `livescore.yml` | Adresse, Port, Datenverzeichnis, Anmeldung | dauerhaft für die Installation | Administrator in der Datei |
| Zugangsdaten `auth.yml` | Passworthashes der Konten `admin` und `operator` | dauerhaft | Weboberfläche `/users`, CLI `--reset-admin-password` |
| Veranstaltungsdaten im Datenverzeichnis | Veranstaltung, Sportprofil, Play Areas, Teilnehmer, Spiele, aktive Auswahl | je Veranstaltung | Weboberfläche unter **Veranstaltungen** und **Konfiguration**, siehe [Bedienung](OPERATOR.md#veranstaltung-vorbereiten) |

Umgebungsvariablen werden für die Konfiguration nicht verwendet.

### 2. Speicherorte

| Betrieb | Serverkonfiguration | Zugangsdaten | Veranstaltungsdaten |
|---|---|---|---|
| Linux-Dienst | `/etc/livescore/livescore.yml` | `/etc/livescore/auth.yml` | `/var/lib/livescore/data/` |
| Checkout, manueller Start | `config/livescore.yml` | `config/auth.yml` | `data/` (über `data_dir: ../data`) |

Welche Datei der Dienst liest, steht in `installation.json` der installierten
Laufzeit (`/opt/livescore/current/installation.json`); der Wrapper
`livescore` übergibt sie an den Server. Alle weiteren Installationspfade nennt
die Tabelle unter [Erstinstallation](#erstinstallation), den Aufbau des
Datenverzeichnisses das [Datenmodell](DATA_MODEL.md#dateien-und-migration).

### 3. Einstellungen

Beispiel für den Checkout (`config/livescore.yml`):

```yaml
bind_host: 0.0.0.0
port: 8730
data_dir: ../data
auth:
  enabled: true
  file: auth.yml
  session_hours: 12
  secure_cookie: false
```

| Einstellung | Bedeutung | Zulässige Werte | Standard |
|---|---|---|---|
| `bind_host` | Adresse, an die der Server bindet | `0.0.0.0` für alle Netzwerkschnittstellen, `127.0.0.1` nur lokal, oder eine eigene Adresse | Pflichtangabe; Installer: `0.0.0.0` |
| `port` | TCP-Port für Oberfläche und API | ganze Zahl 1–65535 | Pflichtangabe; Installer: `8730` |
| `data_dir` | Veranstaltungsdateien und aktive Auswahl | Pfad; der Linux-Installer verlangt einen Ort innerhalb `/var/lib/livescore/data` | Installer: `/var/lib/livescore/data` |
| `data_file` | Legacy-Option statt `data_dir`; ihr Elternverzeichnis wird das Datenverzeichnis | Dateipfad | – |
| `auth.enabled` | Anmeldung für Bedienung und Verwaltung | `true`, `false` | `true` |
| `auth.file` | Passwortdatei | Pfad; der Linux-Installer verlangt einen Ort innerhalb `/etc/livescore` | `auth.yml` |
| `auth.session_hours` | Session-Laufzeit ab Anmeldung | ganze Zahl 1–168 | `12` |
| `auth.secure_cookie` | Cookies nur über HTTPS senden | `true` bei HTTPS, `false` für lokalen HTTP-Zugriff | `false` |
| `auth.password_min_length`, `auth.password_max_length` | Länge neuer Passwörter in Zeichen (Oberfläche, Reset); vorhandene bleiben gültig | 1 ≤ Minimum ≤ Maximum ≤ 1024; ungültig: Vorgabe mit Meldung im Log und beim Reset, kein Startabbruch | `5`, `1024` |
| `auth.trusted_proxies` | Reverse Proxys, deren `X-Forwarded-For` das Anmeldelimit auswertet, siehe [HTTPS](#https) | Liste von IP-Adressen, keine Netze oder Namen | `[]` |

Genau eine der Optionen `data_dir` oder `data_file` angeben. Unbekannte
Schlüssel oder ungültige Werte führen zum Startabbruch.
[Migration und Dateiformat](DATA_MODEL.md#dateien-und-migration).

Nicht einstellbar: die beiden festen Konten `admin` und `operator`.
Neue Schlüssel wie `auth.password_min_length` erst nach dem Upgrade auf eine
Version eintragen, die sie kennt; ältere Versionen lehnen sie ab.

### 4. Prioritäten

- `livescore --config PFAD` auf der Kommandozeile hat Vorrang vor dem Pfad aus
  `installation.json`; ohne beides gilt `config/livescore.yml` neben dem
  Programm.
- Relative Daten- und Auth-Pfade beziehen sich auf das Verzeichnis der
  Config-Datei, nicht auf das Arbeitsverzeichnis.
- Fehlt ein Schlüssel unter `auth`, gilt sein Standardwert aus Abschnitt 3.

### 5. Einrichtung und Änderung

Für die Installation `/etc/livescore/livescore.yml` bearbeiten, danach:

```sh
sudo systemctl restart livescore
sudo journalctl -u livescore -n 100 --no-pager
```

Eine eigene Config kann beim manuellen Start angegeben werden:

```sh
.venv/bin/python -m livescore --config config/local.yml
```

Genau einen Serverprozess pro Datenverzeichnis starten. Separate Instanzen
benötigen getrennte Daten- und Auth-Dateien sowie Ports. JSON-Dateien nur bei
beendetem Server manuell bearbeiten; `auth.yml` nicht von Hand bearbeiten.
Ungültige Konfiguration oder beschädigte vorhandene Daten führen zum Startabbruch
und werden nicht durch Standarddaten ersetzt.

Host und Port sind frei konfigurierbar. Der Installer unterstützt Datenpfade
innerhalb `/var/lib/livescore/data` und Auth-Pfade innerhalb `/etc/livescore`.
Andere Pfade sind beim manuellen Checkout-Betrieb möglich, werden vom automatischen
Deployment aber abgewiesen, damit Backup, Rechtevergabe und Uninstall keine
beliebigen fremden Verzeichnisse betreffen.

Ein vorhandener Checkout mit lokalen Daten wird nicht automatisch verschoben.
Für eine Übernahme den bisherigen Prozess kontrolliert beenden, die neue
Installation stoppen, vorhandene Config passend übertragen und Event-Verzeichnis
samt Auswahlzeiger sowie Auth-Datei gesichert übernehmen. Pfade anpassen und
Dateien dem Dienstkonto `livescore` zuordnen. Erst nach Prüfung starten; die alten
Originale als Backup behalten. Diese Übernahme wird nicht durch einen Reinstall
erzwungen. Niemals zwei Prozesse auf dasselbe Datenverzeichnis starten.

`livescore` ohne Option startet den Server im Vordergrund; bei laufendem Dienst
verhindert die Prozesssperre eine zweite Instanz. Für normale Bedienung den
Systemdienst verwenden. `livescore --config PFAD` ermöglicht einen ausdrücklich
separaten manuellen Betrieb. `python -m livescore --version` funktioniert in der
venv ebenfalls; beide CLI-Varianten und die Web-API lesen `VERSION`.

### 6. Wirksamkeit

| Änderung | Wirksam |
|---|---|
| `livescore.yml`, alle Einstellungen einschließlich `auth.*` | nach `sudo systemctl restart livescore`; der Neustart beendet alle Sessions |
| Passwort über `/users` | sofort; Sessions des betroffenen Kontos werden beendet |
| Passwort über `sudo livescore --reset-admin-password` | ohne Neustart; die CLI fordert beim laufenden Dienst einen Reload der Zugangsdaten an (`systemctl reload livescore`), siehe [Admin-Passwort vergessen](#admin-passwort-vergessen) |
| Veranstaltungsdaten über die Weboberfläche | sofort |

### 7. Geheimnisse und Berechtigungen

- `auth.yml` enthält nur scrypt-Hashes, keine Klartextpasswörter. Der Installer
  legt sie bei der Erstinstallation mit je einem Zufallspasswort für `admin` und
  `operator` an, siehe [Benutzer und Passwörter](#benutzer-und-passwörter). Sie
  wird atomar geschrieben und ist nur für ihren Eigentümer lesbar.
- `/etc/livescore` und `/var/lib/livescore` haben den Modus `0750`,
  `livescore.yml` `0640`; Eigentümer ist das Dienstkonto `livescore`. Der Dienst
  darf in beide Verzeichnisse schreiben, weil er `auth.yml` und die
  Veranstaltungsdaten pflegt.
- Passwörter werden nur interaktiv abgefragt, nie als Argument übergeben.
  Fehlermeldungen des Installers und des Auth-Reloads enthalten keine
  Dateiinhalte oder Hashes.
- Upgrade-Sicherungen unter `/var/lib/livescore/backups` enthalten
  `auth.yml` und damit Passworthashes. Nach jedem erfolgreichen Upgrade bleiben
  die drei jüngsten, siehe [Upgrade](#upgrade).
- `livescore --status` und `livescore --check` geben keine Geheimnisse aus.

### 8. Installation, Aktualisierung, Entfernen

| Vorgang | Wirkung auf Konfiguration und Daten |
|---|---|
| Installation | legt `livescore.yml` und `auth.yml` nur an, wenn sie fehlen (Zufallspasswörter, einmal angezeigt); Seed nur bei leerem Datenverzeichnis, siehe [Erstinstallation](#erstinstallation) |
| Upgrade | ersetzt keine Config; bricht ab, wenn `livescore.yml` fehlt; ändert `auth.yml` nie und meldet eine fehlende oder unbrauchbare Datei als Hinweis; prüft Config und Veranstaltungsdaten mit dem neuen Programm vor dem Umschalten; sichert Config und Daten nach `/var/lib/livescore/backups/`; ergänzt fehlende Standardprofile, siehe [Upgrade](#upgrade) |
| Deinstallation | Config, Zugangsdaten, Veranstaltungsdaten, Backups und Dienstkonto bleiben, siehe [Deinstallation](#deinstallation) |
| `--purge` | löscht nach Rückfrage oder mit `--yes` zusätzlich `/etc/livescore` und `/var/lib/livescore` samt Backups sowie das vom Installer angelegte Dienstkonto |

### 9. Prüfung und Fehlerdiagnose

- `livescore --status` lädt `livescore.yml` mit demselben Parser wie der Server
  und meldet eine ungültige Datei mit Exitcode 2; Einzelheiten und alle
  Exitcodes unter [Erstinstallation](#erstinstallation). Ohne Leserecht nimmt
  er die Installer-Standardwerte an und weist darauf hin.
- Die Veranstaltungsdaten prüft `--status` nicht, sondern
  `sudo livescore --check`; das Upgrade prüft sie zusätzlich vor dem Umschalten.
  Eine fehlende oder unbrauchbare `auth.yml` sperrt nur die Anmeldung; beide
  Befehle zeigen das als Anmeldezustand, siehe
  [Benutzer und Passwörter](#benutzer-und-passwörter).
- Ursache eines Startabbruchs: `sudo journalctl -u livescore -n 100 --no-pager`.
- „läuft noch <Version> (<Commit>, <Branch>), Neustart nötig“ in `--status`
  bedeutet: Das Programm wurde aktualisiert, der laufende Prozess aber nicht neu
  gestartet. Das gilt auch für einen neuen Commit mit gleicher Version. Ein Prozess
  bis 0.3.0 meldet keinen Commit; dann entscheidet die Version allein.

### HTTPS

Vor Internetfreigabe noch aktive Startpasswörter älterer Installationen ändern, HTTPS über einen Reverse Proxy
einrichten und `auth.secure_cookie: true` setzen. Nur den HTTPS-Zugang öffentlich
erreichbar machen; den LiveScore-Port nicht direkt freigeben.
Bei einem Proxy auf demselben Rechner kann LiveScore an `127.0.0.1` gebunden werden.

Der Proxy muss den öffentlichen `Host` erhalten und WebSocket-Upgrades weiterleiten,
damit Browser-Origin und Host übereinstimmen. Uvicorn vertraut keinen
Forwarded-Headers; die Cookie-Sicherheit wird ausdrücklich konfiguriert.

Das [Anmeldelimit](#benutzer-und-passwörter) zählt je Client-Adresse. Hinter
einem Proxy sieht LiveScore nur dessen Adresse; alle Clients teilen sich dann
ein Limit. Abhilfe:

- Adresse des Proxys eintragen, zum Beispiel `trusted_proxies: [127.0.0.1]`
  unter `auth`.
- Der Proxy hängt die Adresse seiner Gegenstelle an `X-Forwarded-For` an
  (nginx: `proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;`).
- Nur bei Anfragen von eingetragenen Proxys gilt der rechte Eintrag, der
  selbst kein eingetragener Proxy ist. Weiter links stehende Einträge kann der
  Client selbst setzen; sie bleiben unbeachtet.
- Anfragen anderer Absender: Header wird ignoriert.

Bei getrennten Maschinen auch die Verbindung zum Backend absichern.
TLS, Zertifikate und Firewall richtet der Betreiber ein.

## Benutzer und Passwörter

| Benutzer | Berechtigung |
|---|---|
| `operator` | Bestehende Veranstaltungsdetails bearbeiten, Teilnehmer- und Spielplanlisten (CSV, XLSX) importieren, auswählen, exportieren und Spiele bedienen |
| `admin` | zusätzlich Passwörter verwalten und Veranstaltungen zurücksetzen/ersetzen |

Der Installer legt beide Konten mit je einem Zufallspasswort (20 Zeichen) an und
zeigt sie einmal an. Es gibt kein festes Startpasswort. Installationen älterer
Versionen behalten ihre Passwörter; ein noch aktives Startpasswort
(`admin`/`admin`, `operator`/`operator`) bleibt gültig, bis es geändert wird.
Log und `/users` weisen darauf hin; ein Admin mit Startpasswort wird wie bisher
zuerst zu `/users` geführt. Neue Passwörter müssen innerhalb der Grenzen
liegen (Vorgabe 5–1024 Zeichen, siehe `auth.password_min_length`); unter
12 Zeichen gibt es einen Hinweis, keine Sperre. Sie müssen
lang sein und werden zweimal eingegeben. Das alte Passwort ist nicht erforderlich.
Operatoren ändern ihr Passwort über den Admin. Weitere Benutzer oder Rollen
können nicht angelegt werden.

Passwortänderungen melden alle Sessions des betroffenen Accounts ab.
Ein Serverneustart beendet alle Sessions, erhält aber Passwörter und Veranstaltungsdaten.
Die Passwortdatei enthält scrypt-Hashes; sie nicht von Hand bearbeiten. Im
Checkout liegt sie unter `config/auth.yml`. Der Dienst legt keine Konten an und
schreibt die Datei beim Start nie neu.

- **Datei fehlt, ist leer, unlesbar oder ohne gültiges Konto:** Der Dienst startet
  trotzdem. Nur die Anmeldung ist gesperrt (HTTP 503 mit Hinweis auf
  `sudo livescore --reset-admin-password`). `GET /api/v1/live`,
  `GET /api/version` und laufende Anzeigen bleiben verfügbar. Fehlt die Datei,
  legt der Reset sie mit dem Konto `admin` an; das Operator-Konto richtet der
  Admin danach unter `/users` ein.
- **Einzelne ungültige oder unbekannte Einträge:** werden ignoriert und im Log
  genannt. Die nächste Passwortänderung sichert die Datei vorher als
  `auth.yml.defekt-<Zeitstempel>` und nennt die nicht übernommenen Einträge.
- **Reload im Betrieb:** Fehlt dabei ein bisher gültiges Konto oder ist die
  Datei unbrauchbar, bleibt der bisherige Stand samt Sessions aktiv.

Anmeldelimit (feste Werte, Zeitfenster 5 Minuten):

- Je Client höchstens 10 fehlgeschlagene Anmeldungen, danach HTTP 429
  („Zu viele Anmeldeversuche“). Andere Clients melden sich weiter an.
- Erfolgreiche Anmeldungen zählen nicht und setzen den Zähler des Clients zurück.
- Ab 100 Fehlversuchen aller Clients zusammen ist jede Anmeldung gesperrt.
- Laufende Sessions bleiben angemeldet; ein Neustart setzt das Limit zurück.
- Hinter einem Reverse Proxy `auth.trusted_proxies` setzen, siehe [HTTPS](#https).

Die Live-Daten unter `GET /api/v1/live` und der Spielplan unter
`GET /api/v1/schedule` bleiben öffentlich lesbar.
Die übrigen fachlichen APIs und der WebSocket verlangen bei aktiviertem Auth
eine Anmeldung. `/docs`, `/redoc` und `/openapi.json` sind Admin-only.
Details zur Anmeldung eigener Clients stehen in der [API](API.md#anmeldung-eigener-clients).
Bei ausdrücklich deaktiviertem Auth sind Fachfunktionen ohne Login verfügbar,
die Passwortverwaltung ist deaktiviert.

Die Pflege der Profilbibliothek, das Ersetzen und Zurücksetzen von Veranstaltungen und die
Benutzerverwaltung sind Admin-Aufgaben. Anlegen, Importieren als neue Veranstaltung und das
Übernehmen eines Bibliotheksprofils darf auch der Bediener.
Die Profilbibliothek liegt in `data_dir/sport-profiles.json` und ist in den vorhandenen
Daten-Backups und Upgrade-Sicherungen enthalten. **Version 0.2.2** kann über
`sudo livescore --upgrade` von GitHub/main installiert werden. Die sieben
Standardprofile erscheinen automatisch unter **Einrichtung → 1 Sportprofil**;
bestehende Veranstaltungsprofile und Administratoränderungen bleiben erhalten.
Es ist kein zusätzlicher Importbefehl nötig. Vorhandene Veranstaltungsdateien benötigen
keine manuelle Migration. Externe Anwendungen müssen die [aktuelle Live-API](API.md)
mit Anzeigevorgaben und nullable Werten berücksichtigen.

### Admin-Passwort vergessen

Auf dem Linux-Dienstrechner:

```sh
sudo livescore --reset-admin-password            # admin
sudo livescore --reset-admin-password operator   # operator
```

Das neue Passwort wird zweimal verdeckt abgefragt. Die CLI speichert es atomar
und fordert beim passenden laufenden systemd-Dienst einen Auth-Reload an.

- **Unabhängig von `livescore.yml`:** Der Reset liest daraus nur `auth.file`
  und die Längengrenzen. Ist die Datei defekt oder um unbekannte Schlüssel
  ergänzt, nennt er die verwendeten Ersatzwerte und arbeitet weiter.
- **Defekte `auth.yml`:** Der Reset sichert sie vorher als
  `auth.yml.defekt-<Zeitstempel>` (gleiche Rechte), übernimmt gültige Konten
  und nennt nicht übernommene Einträge. Eine fehlende Datei legt er an.
- **Leerzeichen am Rand** entfernt der Reset wie Anmeldung und Oberfläche und
  sagt es.
- **Rückgabe:** 0 gesetzt, 1 nicht gesetzt, 2 ungültiger Benutzer. Jede
  Änderung steht ohne Geheimnisse im Syslog (`livescore`, Facility `auth`);
  Änderungen über `/users` im Dienstlog. Der Reload lädt nur Passwörter neu;
Operator-Sessions, WebSockets und Live-Daten bleiben erhalten.
Das Dienstlog bestätigt den asynchronen Reload:

```sh
sudo journalctl -u livescore -n 100 --no-pager
```

Ohne laufenden systemd-Dienst wird das Passwort ebenfalls gespeichert.
Ein laufender Standalone-Prozess unter Linux/Unix benötigt anschließend
`kill -HUP <geprüfte-LiveScore-PID>`; sonst gilt die Änderung beim nächsten Start.
Im Checkout die passende Config verwenden:

```sh
.venv/bin/python -m livescore --config config/local.yml --reset-admin-password
```

Ungültige neue Auth-Daten werden beim Reload abgewiesen; bisherige Credentials
bleiben im Speicher aktiv. Bei älteren Prozessen ohne SIGHUP-Unterstützung oder
einem fehlgeschlagenen Reload kann das Passwort bereits gespeichert sein,
obwohl die CLI einen Fehler meldet. Erst Dienstlog und Prozessstand prüfen;
nicht blind erneut zurücksetzen. Beide Passwörter vergessen: beide per CLI
oder zuerst Admin per CLI, anschließend Operator unter `/users` neu setzen.

## Upgrade

```sh
sudo livescore --upgrade
# Alternativ eine zuvor geprüfte lokale Quelle:
sudo livescore --upgrade --source /pfad/zum/LiveScore-Checkout
```

Das Upgrade lädt den Branch der Installation, in der Regel `main`, aus dem festen
öffentlichen GitHub-Repository ohne Anmeldung in ein temporäres Verzeichnis
innerhalb der Installation
(siehe [GitHub-Zugang](#github-zugang-öffentliches-repository)). Den Branch
liest es aus `installation.json`. Ist er dort unbekannt, meldet es „Branch der
Installation unbekannt, verwende main.“ und lädt `main`. Gibt es den Branch auf
GitHub nicht mehr, bricht es ohne Änderung ab. Den Branch wechselt nur
`--source`: Mit `--source` wird stattdessen ein lokaler Checkout verwendet, und
dessen Branch gilt für spätere Upgrades. Es führt keinen Git-Pull in lokalen
Betreiberdaten aus und benötigt keinen Git-Checkout in der installierten Laufzeit.
Version und Commit werden verglichen: Bei gleicher Version und gleichem
sauberem Commit meldet es „bereits aktuell“ und ändert nichts, ohne Neubau,
Sicherung oder Neustart. Ein neuer Commit derselben Versionsnummer wird
installiert; Versionsrückschritte werden abgewiesen. Commit, Branch und Quelle
stehen in `installation.json` der Laufzeit; `livescore --version` zeigt sie.
Von 0.2.2 und älter läuft das Upgrade noch mit dem alten Installer ohne
Commit; das nächste Upgrade ergänzt ihn einmalig.

Ein Upgrade ergänzt installierte Standardprofile der Bibliothek einmal um neue
Felder, Ergebnisarten, Funktionen und Einzelwerte wie `match_term`; Texte und bewusste
Änderungen bleiben. Veranstaltungskopien ändert es nie. Einzelheiten stehen unter
[Bereitstellung und Datenerhalt](SPORT_PROFILES.md#bereitstellung-und-datenerhalt).

Ablauf:

1. Installierte Version und Zielversion nennen; Installation exklusiv sperren.
2. Neue Programmdateien und neue venv neben der bisherigen Laufzeit anlegen.
3. Requirements installieren, `pip check`, Python-Kompilation und Seedvalidierung.
4. Vorhandene Config- und Eventdateien lesend validieren. `auth.yml` wird nie
   geändert; fehlt sie oder ist sie unbrauchbar, nennt das Upgrade den Reset-Befehl
   und fährt fort (nur die Anmeldung ist gesperrt).
5. Eigenen Dienst stoppen und Config/Auth sowie alle Veranstaltungsdaten sichern.
6. `current` atomar umschalten, Unit aktualisieren, einen zuvor laufenden Dienst neu
   starten und öffentliche Versionsantwort sowie systemd-Status prüfen. Ein gestoppter
   Dienst bleibt gestoppt.
7. Bei Fehlern nach dem Umschalten zur bisherigen Laufzeit/Unit zurückkehren und
   einen zuvor laufenden Dienst wieder starten. Config/Auth/Eventdaten werden nicht
   durch alte Sicherungen überschrieben.

Der letzte vorherige Programmstand bleibt zusätzlich unter `releases/` erhalten;
ältere Programmlaufzeiten werden nach erfolgreichem Upgrade entfernt. Von den
Sicherungen unter `/var/lib/livescore/backups` (`before-<Zeitpunkt>-…`) behält ein
erfolgreiches Upgrade die drei jüngsten, einschließlich der eigenen; ältere löscht
es und nennt sie. Ein fehlgeschlagenes Upgrade, die Installation und der Start
löschen keine Sicherung; andere Einträge im Verzeichnis bleiben unberührt.
Das Upgrade führt das Installationsprogramm der bisher installierten Version aus.
Nach einem Upgrade von 0.2.x bleiben deshalb noch alle Sicherungen; erst das nächste
erfolgreiche Upgrade behält nur die drei jüngsten.
`sudo livescore --status` zeigt Anzahl und Größe. Die Sicherungen enthalten
vertrauliche Passworthashes und ersetzen keine eigene Sicherung, siehe
[Backup](#backup). Ein manueller Code-Rollback erfordert einen gestoppten Dienst und das
Zurücksetzen des `current`-Links auf den vorherigen Laufzeitpfad. Liest die ältere
Version die Daten nicht mehr, etwa 0.4.1 nach einem Upgrade auf einen Stand mit
`match_term` (siehe [Dateien und Migration](DATA_MODEL.md#dateien-und-migration)), gehören
dazu auch Daten und Profilbibliothek aus der Sicherung dieses Upgrades, wie unter
[Backup](#backup) beschrieben. Änderungen seit dem Upgrade gehen dabei verloren.

Lokale Config wird nicht ersetzt. Auth-Hashes, Passwörter, Eventdateien, aktive
Auswahl, Scores, Fouls und Officials bleiben erhalten. Es gibt keine zusätzliche
Datenmigration. Ein Neustart beendet wie bisher alle Browser-Sessions; danach
neu anmelden. Upgrades in einer geplanten Betriebspause durchführen.

Bei Stromverlust während eines Deployments bleiben die Programmlaufzeiten und
persistenten Daten separat erhalten; die atomare Umschaltung ist kein Ersatz für
Backups. Nach einem unterbrochenen Vorgang `current`, Config und Dienststatus
prüfen und gegebenenfalls den letzten Programmstand aktivieren.

## Backup

Für eine vollständige Sicherung den Server kontrolliert beenden und das gesamte
Datenverzeichnis mit `events/`, `imports/` und `active-event.json` kopieren.
Serverkonfiguration und Auth-Datei ebenfalls sichern. Bei der Dienstinstallation
sind dies `/var/lib/livescore/data` und `/etc/livescore`. Lock-Dateien sind keine
Nutzdaten. Die Auth-Datei und Upgrade-Backups enthalten vertrauliche Passworthashes.
Die Upgrade-Sicherungen sind kein Ersatz für eine eigene Sicherung: Sie liegen auf
demselben Rechner, und nur die drei jüngsten bleiben.

Ein JSON-Export im Browser ist ein konsistenter Snapshot einer einzelnen Veranstaltung
und kann auf einer anderen Instanz importiert werden. Er enthält keine Passwörter,
keine gespeicherte Reset-Grundlage und keinen Auswahlzeiger. Separate Exporte
sind kein zeitgleicher Gesamtsnapshot des Datenverzeichnisses.

Für eine Wiederherstellung den Server stoppen, die gesicherten Dateien an ihre
konfigurierten Pfade zurückkopieren und bei einer Dienstinstallation den Zugriff
des Kontos `livescore` auf Config/Auth und Daten sicherstellen. Danach starten und
aktive Veranstaltung sowie Live-Zustand prüfen.

## Deinstallation

```sh
sudo livescore --uninstall
# Gleichwertig: sudo /opt/livescore/current/uninstall.sh oder sudo ./uninstall.sh im Checkout
```

Entfernt ausschließlich LiveScore-Unit, CLI und Programmlaufzeiten inklusive venv.
**Config, Auth, Veranstaltungsdaten, Backups und das Dienstkonto bleiben erhalten.**
Eine spätere Installation übernimmt diese Daten, ohne Veranstaltungen oder
Passwörter zurückzusetzen. Ein normaler Reinstall bei noch installiertem Programm
bricht kontrolliert mit Verweis auf `livescore --upgrade` ab.

Nur wenn auch alle lokalen Daten und Passwörter ausdrücklich gelöscht werden sollen:

```sh
sudo livescore --uninstall --purge
# Ohne Rückfrage, etwa in Skripten:
sudo livescore --uninstall --purge --yes
```

`--purge` entfernt auch `/etc/livescore` und `/var/lib/livescore` samt Backups.
Vorher nennt der Befehl die Pfade und fragt am Terminal nach (`[j/N]`). Ohne
Zustimmung, ohne Terminal und ohne `--yes` bricht er mit Exit 1 ab und ändert
nichts. Nach einem normalen Uninstall fehlt das Kommando `livescore`; dann
`sudo ./uninstall.sh --purge` im Checkout verwenden.

Das Dienstkonto `livescore` entfernt `--purge` nur, wenn der Installer es selbst
angelegt hat. Das belegt die Datei `.livescore-account` im Datenverzeichnis, die
der Installer beim Anlegen des Kontos schreibt. Ein vorher angelegtes oder fremdes
Konto bleibt bestehen, und der Befehl sagt das; andere Konten werden nie verändert.

## Isolierte Verifikation

```sh
./install.sh --staging-root "$PWD/.test-artifacts/manual-install"
.test-artifacts/manual-install/usr/local/bin/livescore --version
.test-artifacts/manual-install/usr/local/bin/livescore --upgrade --source "$PWD"
./uninstall.sh --staging-root "$PWD/.test-artifacts/manual-install"
.venv/bin/python tests/deployment_smoke.py
.venv/bin/python tests/auth_recovery_smoke.py
```

Staging bildet alle Installationspfade unter dem angegebenen Root ab. Es erstellt
keine Systemkonten, ruft kein systemctl auf und startet keinen Dienst. CLI und
venv sind echt; ein manueller Teststart benötigt einen freien, ausdrücklich in
der Staging-Config gewählten Port. Der Staging-Pfad wird in der installierten
CLI hinterlegt, damit Upgrade/Uninstall ebenfalls isoliert bleiben.

Der Deployment-Smoke erstellt echte venvs und installiert die Requirements,
startet ausschließlich eigene Loopback-Prozesse und prüft Fresh-Seed, geändertes
Admin-Passwort, Live-Score/Fouls, Upgrade, Restart, Reinstall-Abweisung,
Uninstall-Datenerhalt und Purge. Unit-Tests ergänzen Schreibfehler, Rollback,
Deployment-Lock, Fremdpfadschutz und Seed-Grenzfälle sowie mit einem Fake-`git`
den öffentlichen Download ohne Passwortabfrage, Fehlerbehandlung und das Löschen
des Download-Verzeichnisses. `tests/deployment_smoke.py --remote-upgrade` prüft den
Download von GitHub/main ohne Anmeldung. Browser-Smokes prüfen die
Version auf allen fünf Seiten und EN/DE/CS sowie die bisherigen Bedienabläufe.

Lokal laufen diese Tests nur unter `.test-artifacts/`.
Der Recovery-Smoke hält ein echtes Live-Spiel mit Score, Fouls und zweiter Periode
aktiv, verwendet echte verdeckte PTY-Eingabe und sendet echtes SIGHUP an denselben
Server-PID. Ein isolierter `systemctl`-Stub führt den mitgelieferten ExecReload-Befehl
aus; er kontaktiert niemals Host-systemd. Währenddessen werden Live-GETs fortlaufend
geprüft sowie bestehende Operator-Session und WebSocket beibehalten. Die Auth-Tests
prüfen zusätzlich parallele Web-/CLI-Transaktionen, veraltete Admin-Requests,
Dateifehler und ungültigen Reload ohne Verlust der funktionierenden Credentials.
Ein echter systemweiter Installations-/systemd-Test wurde dort nicht ausgeführt;
die bestehende Instanz und andere Dienste bleiben unberührt.
