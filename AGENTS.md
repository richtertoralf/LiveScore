# Arbeitsregeln für Coding-Agenten

## Projekt und Navigation

LiveScore ist eine lokale Webanwendung zur einfachen Erfassung von Live-Spielständen bei Turnieren.

Das Projekt ist bewusst kein vollständiges Turniermanagement. Es verwaltet die für die Liveproduktion benötigten Veranstaltungsdaten, Teilnehmer, Spielplaninformationen und den aktuellen Spielzustand. Eine HTTP-API stellt den Live-Zustand für GFX- und andere Produktionssysteme bereit.

Diese Datei beschreibt, wie in diesem Repository gearbeitet wird. Die fachliche Zielstellung und der gewünschte MVP stehen in `README.md`. Vor Änderungen zuerst den vorhandenen Code, `README.md`, vorhandene Tests und gegebenenfalls weitere projektspezifische Dokumentation lesen.

Solange keine speziellere Dokumentation vorhanden ist, ist `README.md` die maßgebliche fachliche Referenz.

## Zentrale Projektregeln

Die folgenden Festlegungen sind Teil des Produktmodells.

### Kein Datenbanksystem

- LiveScore verwendet für den MVP keine SQL-, NoSQL- oder eingebettete Datenbank.
- Persistenter Veranstaltungs- und Live-Zustand wird in einer JSON-Datei gespeichert.
- Keine Datenbank nur aus Bequemlichkeit oder für hypothetische spätere Skalierung einführen.
- Schreibvorgänge müssen robust sein. Nach einem Prozessabbruch darf möglichst keine halb geschriebene JSON-Datei zurückbleiben.
- Bei Änderungen am Persistenzformat Abwärtskompatibilität oder eine klar definierte Migration berücksichtigen.

### Zwei Parteien, keine Home/Away-Annahme

Das Kernmodell besteht aus zwei gegeneinander antretenden Teilnehmern.

Ein Teilnehmer kann eine Mannschaft, Einzelperson oder ein anderes eindeutig bezeichnetes Wettkampfobjekt sein.

Intern keine Fußballannahmen wie `home_team` und `away_team` als allgemeines Domänenmodell einführen.

Im Live-Betrieb wird die tatsächliche räumliche Zuordnung mit `side_l` und `side_r` beschrieben.

### Bedeutung von L und R

`L` und `R` sind Positionsangaben:

- `L` = links im Programmbild beziehungsweise Overlay
- `R` = rechts im Programmbild beziehungsweise Overlay

Sie sind keine dauerhafte Identität eines Teilnehmers.

Der Score gehört immer zum Teilnehmer.

Ein Seitenwechsel vertauscht die Zuordnung der Teilnehmer zu `L` und `R`, niemals deren Score.

Diese Invariante muss durch Tests abgesichert sein.

### Play Area ist neutral

Der interne Begriff für die Wettkampffläche ist `play_area`.

Die sichtbare Bezeichnung ist konfigurierbar, zum Beispiel:

- Field 1
- Table 1
- Court 1
- Mat 1
- Ring A
- Bahn 2

Keine Sportart durch hart codierte Begriffe wie `field` oder `table` erzwingen.

### Score ist neutral

Der Kern verwaltet einen numerischen Score pro Teilnehmer.

Für den MVP genügen:

- `+1`
- `-1`
- Undo

Die Oberfläche darf je nach Konfiguration Begriffe wie Tor, Punkt oder Score anzeigen.

Sportartspezifische Regeln wie Sätze, Karten, Strafen, Torschützen, Tabellenberechnung oder automatische Turnierlogik nur auf ausdrücklichen Auftrag einführen.

### Wettkampfabschnitte und Abschnittspausen

- LiveScore ist ein sportartenneutrales Werkzeug zur manuellen Erfassung, keine Wettkampfregel-Engine.
- Anzahl und Bezeichnung der Abschnitte kommen aus `sport_profile.periods` und `period_label`.
- Halbzeiten, Runden und Sätze verwenden denselben generischen Ablauf; keine feste Anzahl von zwei Abschnitten voraussetzen.
- In der GUI gibt es ausschließlich Pausen zwischen Abschnitten, dargestellt durch `intermission`.
- Unterbrechungen innerhalb eines Abschnitts, etwa Verletzungen oder Time-outs, werden nicht erfasst.
- Kein allgemeiner Pause-/Fortsetzen-Button, keine Uhr, automatische Pausendauer oder automatischer Abschnittswechsel.
- Der nächste Abschnitt wird in der GUI während der Abschnittspause nach Bestätigung gestartet; eine versehentliche Pause lässt sich ohne Abschnittswechsel aufheben.
- Seitenwechsel ist unabhängig vom Abschnittswechsel. Score, Counter und Undo bleiben in der Abschnittspause bedienbar.
- Operator und Admin können das ausgewählte vorbereitete, laufende oder beendete Spiel nach Bestätigung zurücksetzen und die Paarung erneut vorbereiten. Andere Spiele bleiben unverändert.
- `match_reset` erhält das Protokoll und begrenzt Undo auf den neuen Spielversuch; Kontrollrevisionen werden nicht wiederverwendet.
- Wiederöffnen eines versehentlich beendeten Wettkampfs führt direkt zu `live`, mit unveränderten Scores, Seiten, Abschnitt und Countern.

### Sportprofilverwaltung

- Sportprofile konfigurieren Darstellung und manuelle Erfassung, keine Sportregeln.
- Nur Admins pflegen die Profilbibliothek und ersetzen oder setzen ganze Veranstaltungen zurück. Bediener legen Veranstaltungen an, importieren sie als neue und übernehmen Bibliotheksprofile unverändert; der Server prüft das (#64).
- Die unabhängige JSON-Profilbibliothek wird über die Weboberfläche verwaltet.
- Eine Veranstaltung erhält eine vollständige Kopie; Bibliotheksänderungen verändern keine Veranstaltung.
- Alle Profil- und Countertexte für DE/EN/CS stehen gemeinsam in `translations` desselben Profils und sind gemeinsam bearbeitbar.
- Abschnittsanzahl, Counter-IDs und Rücksetzverhalten bleiben fest, solange Spiele vorbereitet oder gespielt sind; Texte und Anzeigegrenzen bleiben bearbeitbar. Nach ausdrücklichem Zurücksetzen aller Spiele ist die Struktur wieder frei.
- Bestehende Prag-Dateien bleiben ladbar. Kein automatisches Umschreiben beim Lesen.
- Die Live-API verwendet für alle Profile generische Abschnittscodes und aufgelöste Profiltexte.

### Externe Turniersysteme sind keine Laufzeitabhängigkeit

Spielpläne können später aus Tournify, CSV, JSON oder anderen Quellen übernommen werden.

Ein Import ist ein Adapter zur lokalen Konfiguration.

Die Live-Erfassung und `GET /api/v1/live` müssen ohne Internet und ohne Erreichbarkeit eines externen Dienstes funktionieren.

Keine zentrale Geschäftslogik an ein bestimmtes externes Turniersystem koppeln.

## Bedienablauf

Der Live-Betrieb soll dem Bediener einen klaren linearen Ablauf geben:

```text
nächstes Spiel
    ↓
Paarung bestätigen oder korrigieren
    ↓
L / R zuordnen
    ↓
Spiel starten
    ↓
Score erfassen
    ↓
bei Bedarf Abschnittspause / nächster Abschnitt / Seitenwechsel
    ↓
Spiel beenden und Ergebnis bestätigen
    ↓
nächstes Spiel
```

Die GUI ist für den Einsatz am Wettkampftag gedacht.

Deshalb:

- mobile-first entwickeln
- große, eindeutig beschriftete Bedienelemente verwenden
- häufige Aktionen mit möglichst wenigen Klicks erreichbar machen
- kein unnötiges Menü während eines laufenden Spiels
- Score-Klicks nicht mit Bestätigungsdialogen bremsen
- `UNDO` deutlich sichtbar halten
- kritische Aktionen wie `Spiel Ende` gegen versehentliche Bedienung schützen
- den laufenden Wettkampf („LÄUFT“) und die jeweilige Abschnittspause deutlich anzeigen

Komplexität darf nicht vom Backend in die Bedienoberfläche verschoben werden.

## Zustandsmodell

Für den MVP die Zustände klein und eindeutig halten:

```text
scheduled
ready
live
paused
finished
```

`paused` bleibt nur als gespeicherter Legacy-Status für Bestandsdaten erhalten.
Die `pause`-/`resume`-Endpunkte sind seit 0.2.2 entfallen; weder GUI noch API
erzeugen ihn. Die aufbereitete Live-Ausgabe stellt ihn als `live` dar;
`period_info.intermission` kennzeichnet die Abschnittspause.
Rohe Match-Daten und Exporte behalten den gespeicherten Legacy-Wert.

Erlaubte Übergänge sollen explizit implementiert und getestet werden.

Insbesondere:

- ein nicht vorbereitetes Spiel nicht versehentlich starten
- ein beendetes Spiel nicht stillschweigend weiter verändern
- Abschnittspause und nächster Abschnitt müssen einen eindeutigen Zustand erzeugen
- Seitenwechsel darf keine Score-Zuordnung beschädigen
- nach Neustart muss der persistierte Zustand nachvollziehbar wiederhergestellt werden

Keine komplexe State-Machine-Bibliothek einführen, solange einfache explizite Logik ausreicht.

## API-Regeln

Die externe API ist Teil des Produktvertrags.

Der wichtigste Endpunkt ist:

```http
GET /api/v1/live
```

Er liefert den für die Darstellung bereits aufbereiteten aktuellen Zustand mit einer linken und rechten Seite.

Eine GFX-Engine soll keine Turnier-, Seitenwechsel- oder Sportlogik nachbauen müssen.

Bei Änderungen an diesem Endpunkt:

- bestehende Feldnamen nicht beiläufig umbenennen
- Änderungen bewusst versionieren
- JSON-Beispiele und Tests aktualisieren
- keine internen Implementierungsdetails unnötig nach außen geben

Bedienaktionen dürfen über weitere API-Endpunkte umgesetzt werden. Mutierende Endpunkte müssen Eingaben validieren und dürfen den gespeicherten Zustand nicht inkonsistent hinterlassen.

Für den MVP ist Polling durch die GFX-Engine ausreichend. WebSockets, SSE oder Message Broker nur einführen, wenn ein konkreter Bedarf nachgewiesen ist.

## Ereignisse und Undo

Bedienaktionen sollen nachvollziehbar sein.

Score-Änderungen und relevante Zustandswechsel dürfen als Ereignisse innerhalb der JSON-Struktur protokolliert werden.

Mindestens für Score-Aktionen muss Undo zuverlässig funktionieren.

Beim Entwurf beachten:

- Undo soll die letzte geeignete Bedienaktion zurücknehmen.
- Ein Seitenwechsel darf Scores nicht an die falsche Partei binden.
- Ein Reload der Bedienoberfläche darf keine Aktion erneut auslösen.
- Doppelklicks oder wiederholte HTTP-Anfragen dürfen nicht unbemerkt zu schwer nachvollziehbaren Zuständen führen.

Keine Event-Sourcing-Architektur bauen, wenn eine kleine Ereignisliste den konkreten Bedarf erfüllt.

## Gemeinsame Regeln

Gemeinsam beschlossene Regeln der Produktfamilie. **Heute** beschreibt den
vorhandenen Stand, **Ziel** eine beschlossene, noch offene Umsetzung mit
Issue. Ein Ziel ist kein Auftrag, es nebenbei oder im Vorgriff umzusetzen.

- Verwaltung heute: `livescore --version | --status | --check [DATEI] | --help`,
  `sudo livescore --upgrade [--source] | --uninstall [--purge [--yes]]`;
  `--upgrade` ohne `--source` bleibt auf dem Branch der Installation;
  `--purge` nur nach Rückfrage oder mit `--yes`.
- Releases: Bei einem beauftragten Release erhält der `main`-Commit einen
  unveränderlichen Tag `vX.Y.Z` und ein GitHub Release; nicht jeder Commit ist
  ein Release. Versionsquelle und Badge ändern sich im selben Commit.
  `--upgrade` darf weiterhin neue Commits des vorgesehenen Branches
  übernehmen; `--version` nennt Version und Commit.
- Oberflächen heute: Login und Rollen. Alle Seiten nutzen die unveränderte
  gemeinsame Token-Datei 1.1 (`static/ui-tokens.css`, Prüfsumme in
  `tests/test_ui_standard.py`); Farbwerte stehen sonst nur im Block
  „Fachfarben“. Bedienung dunkel, Einrichtung, Kommentatorenansicht und Login
  hell; alle Seiten mit einem Größensystem aus den geprobten Werten der Bedienung
  (#79). Ein Umschalter Hell/Dunkel gilt je Browser für alle Seiten.
  Einheitliches Kopfband mit Version, aktiver Veranstaltung, Verbindung mit
  Uhrzeit und Seiten in fester Reihenfolge. Zustände als Wort: „LÄUFT“ statt
  „LIVE“, das im gemeinsamen Standard die nachgewiesene Übertragung nach außen
  bezeichnet. Bestätigungen der Bedienung erscheinen als zweiter Schritt in der
  Spielkachel (#73).
- Die Read-API bleibt ohne Anmeldung, ohne Geheimnisse, ohne Nebenwirkungen.
- Python: Unterstützt werden Ubuntu 24.04 LTS mit Python 3.12 und Ubuntu 26.04
  LTS mit Python 3.14; andere Versionen werden nicht eigens unterstützt oder
  getestet. Nichts verwenden, was erst nach 3.12 eingeführt wurde, außer
  ausdrücklich begründet. Bewährte, einfache Lösungen, möglichst wenige
  Abhängigkeiten, keine experimentellen Frameworks. Die Funktion wird für
  beide Zielplattformen nachgewiesen, vorzugsweise auf eigener Infrastruktur;
  GitHub Actions ist keine Pflicht, keine weiteren Versionsmatrizen, keine
  Mehrfachläufe nur wegen verschiedener GitHub-Ereignisse. Installer und
  Upgrader prüfen die Python-Kompatibilität und verwalten die venv; die
  System-Python-Version ersetzen sie nicht. Gilt für jede Änderung;
  Bestehendes wird nicht allein deswegen umgebaut. Heute abweichend: keine;
  Ubuntu 26.04 mit Python 3.14 ist seit 0.3.0 nachgewiesen (`docs/DEVELOPMENT.md`).
- Tests heute: `tools/check.sh` (alle Unit-Tests, auch in einer frischen
  Kopie). Der Prüfbefehl läuft vor dem Merge vollständig lokal; das Ergebnis
  steht im PR.
  Ein Nachweis für Ubuntu 26.04 mit Python 3.14 erfolgt vor Release und
  Feldeinsatz. Auf einem gemeinsam genutzten Rechner warten Prüfläufe nicht
  aufeinander. Nur zeitkritische Läufe (sie messen Zeiten, nehmen Bewegung
  auf oder steuern einen Browser) laufen nicht gleichzeitig mit anderen
  zeitkritischen; die Beteiligten stimmen sich dafür direkt ab.
- Neue technische Bezeichner englisch; vorhandene deutsche Bezeichner nur in
  getesteten Überarbeitungen umbenennen, keine Massenumbenennung.
- Ausgabe, Ziel: Unveränderte Eingangsdaten und wiederholte Zustandsmeldungen
  unterbrechen keine laufende Grafik oder Anzeige und bauen sie nicht neu
  auf. Vorgesehene Wechsel, Zeitsteuerungen und die Wiederherstellung nach
  einer Unterbrechung bleiben zulässig; ein Regressionstest sichert das.
- Einfachheit: die kleinste robuste Lösung, nichts auf Vorrat. Keine zweite
  Implementierung derselben Funktion und kein Sonderweg je Sportart, Marke
  oder Quelle, wo ein allgemeiner Mechanismus reicht. Vor einer größeren
  Erweiterung früh und produktübergreifend klären: fachliches Ziel,
  wiederverwendbare Mechanismen, einfachere Lösung, unvermeidbare
  Komplexität, was dadurch entfallen kann.
- Prüfen: Vorhandene Simulatoren, Originaldaten und Testinfrastrukturen
  sind aktiv und vorrangig zu nutzen, für Module, Adapter, automatische und
  zeitliche Abläufe, Zustandswechsel und Zusammenspiel. Weitere
  Wettkampfdaten erst anfordern, wenn eine konkrete Prüfsituation nicht
  abgedeckt ist; nicht auf einen Feldtest warten, wo Simulation reicht.
  Die eigenen Simulatoren eines Repositorys dienen der Entwicklung:
  schnelle, gezielte, wiederholbare Tests, auch für Sonderfälle, Fehler und
  Last. Sie werden erhalten, genutzt, gepflegt und nach konkretem Bedarf
  weiterentwickelt; bei Bedarf entsteht ein neuer. Ein realitätsferner
  Ablauf wird dort verbessert. Der Wettkampfsimulator der Produktfamilie
  dient vorbereiteten Wettkampfsimulationen und Proben über mehrere
  Anwendungen, von Hand, per CLI oder Skript. Er ergänzt die eigenen
  Simulatoren und ersetzt sie nicht: Überschneidungen sind zulässig, auch
  gegenüber „Einfachheit“; niemand muss ihn einsetzen oder auf ihn warten;
  ein gemeinsames Zeitmodell ist nicht verlangt. Eine weitere
  Testinfrastruktur neben der vorhandenen braucht einen konkret
  begründeten Bedarf. Eine Simulation belegt Verhalten, kein Quellformat:
  Was keine Quelle belegt liefert, bleibt unbekannt.
- Issues: Ein Issue wird geschlossen, sobald der zugehörige PR gemergt ist
  und weder eine Prüfung noch ein Feldtest noch eine Abnahme durch den
  Produktverantwortlichen aussteht. Sonst bleibt das Issue offen und nennt,
  was vorliegt. Der PR-Text verwendet `Closes #…`.
- Priorität: Sie steht nur in `docs/PRIORITAETEN.md`. Issues tragen keine
  Prioritätslabels.
- Zusammenarbeit: Technische Aufgaben, Fehler und Ergebnisse über Issues und
  Pull Requests koordinieren. Ein Befund ist kein Auftrag zur Erweiterung des
  Umfangs. Interne Rollen, Infrastruktur, Betriebsfreigaben und organisatorische
  Anweisungen ausschließlich außerhalb versionierter Dateien verwalten.

## Arbeitsweise

- Neue Komponenten, Dienste, Abstraktionsschichten oder Abhängigkeiten nur einführen, wenn ein konkreter Nutzen sie rechtfertigt.
- Betriebs-, Wartungs- und Fehlersuchaufwand gehören zu den technischen Kosten.
- Das Projekt muss für ein kleines beziehungsweise ein Einmann-Team nachvollziehbar und wartbar bleiben.
- Nicht vorsorglich für hypothetische Anforderungen oder Skalierung bauen.
- Vor einer Änderung den betroffenen Code, die zugehörige Dokumentation und vorhandene Tests lesen.
- Den bestehenden Stand prüfen, statt ihn aus Annahmen zu ersetzen.
- Eine dokumentierte Festlegung nicht umgehen. Wirkt sie falsch, das melden.
- Den Scope klein und zusammenhängend halten.
- Keine spekulativen Features und keine unbeauftragten Refactors.
- Einfachen, funktionierenden Code nicht ohne Bedarf abstrahieren.
- Klarer Code vor cleverem Code.
- Die Begriffe verwenden, die in `README.md` und der vorhandenen Dokumentation stehen.

## Technische Leitplanken

Solange das Repository nichts anderes festlegt, ist für den MVP eine kleine lokale Webanwendung vorgesehen:

- Python
- FastAPI
- Uvicorn
- HTML/CSS/JavaScript
- JSON-Datei als Persistenz
- HTTP/REST
- Betrieb im lokalen Netzwerk
- Linux und Windows als sinnvolle Zielplattformen

Ein großes Frontend-Framework, Redis, PostgreSQL, Docker, Kubernetes oder ein Message Broker sind keine Voraussetzung und sollen nicht ohne konkreten Auftrag eingeführt werden.

Eine zusätzliche Abhängigkeit muss einen nachvollziehbaren Vorteil gegenüber Standardbibliothek oder bereits verwendeten Komponenten bieten.

## Datenmodell und Persistenz

Das gespeicherte Modell soll lesbar und auch außerhalb der Anwendung nachvollziehbar bleiben.

Bevorzugen:

- stabile IDs
- klare Feldnamen
- ISO-Datums- und Zeitformate
- explizite Statuswerte
- lesbare JSON-Struktur

Vermeiden:

- implizite Bedeutung durch Arraypositionen
- versteckte Kopplung zwischen UI-Reihenfolge und Fachlogik
- Score ausschließlich an `L` oder `R` zu speichern
- nicht dokumentierte Magic Values
- unnötig verschachtelte Strukturen

Beim Speichern:

1. neuen Zustand vollständig validieren,
2. in eine temporäre Datei schreiben,
3. Datei vollständig schließen beziehungsweise flushen,
4. die produktive JSON-Datei atomar ersetzen, soweit die Plattform dies unterstützt.

## Auftragsgrenze

- Den beauftragten Scope vollständig umsetzen. Bleibt etwas offen, das sagen.
- Nur den beauftragten Fall umsetzen. Ein Dokument erklärt Hintergrund, es ist kein Auftrag zur Umsetzung aller erwähnten Möglichkeiten.
- Andere Repositories nur auf ausdrücklichen Auftrag ändern.
- Laufende oder externe Umgebungen nur auf ausdrücklichen Auftrag ändern.
- Bestehende Benutzeränderungen, lokale Veranstaltungsdaten und Secrets nicht überschreiben.
- Ein Entwicklungsauftrag umfasst Branch, Commit, Push, Pull Request, Prüfung, Merge nach bestandener Prüfung und den Abschluss des Issues nach „Issues“. Technische Fehler innerhalb des Auftrags werden ohne neuen Auftrag behoben; der Umfang wächst dabei nicht.
- Release und Deployment nur auf ausdrücklichen Auftrag.
- Neue Erkenntnisse und Verbesserungen außerhalb des Auftrags als eigenes Issue erfassen, statt sie nebenbei einzubauen; sie halten die laufende Arbeit nicht an.

## Dokumentationsregel

Dokumentation ist Teil jeder Änderung und beschreibt den Stand des Branches, auf dem sie liegt.

- Jede verbindliche Aussage hat einen Ort; andere Stellen verweisen darauf. Einen Inhalt erst durch einen Verweis ersetzen, wenn er am Zielort vollständig dokumentiert ist. Überholte Aussagen ersetzen oder entfernen; gültige Informationen nicht ohne fachlichen Grund entfernen, sondern bei Bedarf nach `docs/` verschieben.
- **Vor jedem Commit:** betroffene Dokumentation im selben Commit nachführen. Ist keine betroffen, entsteht keine künstliche Änderung.
- **Vor jedem Merge:** Umsetzung gegen die betroffene Dokumentation und die geltenden Regeln prüfen; Folgen für andere Repositories und gemeinsame Schnittstellen nennen; Roadmap (`docs/PRIORITAETEN.md`) und Aufgabenstatus auf den tatsächlichen Stand bringen.
- **Vor jedem Release:** Installation, Konfiguration, Schnittstellen, Bedienung und bekannte Einschränkungen gegen den Release-Stand abgleichen. Nichts Erledigtes steht als offen, nichts Ungeprüftes als abgenommen. Der Release-PR nennt, was fachlich hinzukam, und den Umfang seit dem letzten Release (`git diff --shortstat <letzter Tag>..HEAD`).
- README.md und weitere Projektdokumentation werden auf Deutsch geführt.
- Etablierte technische Fachbegriffe und API-Feldnamen bleiben unverändert.
- Neue Produktregeln nicht ausschließlich im Code verstecken.
- Beispiele müssen zum tatsächlich implementierten Verhalten passen.
- Noch nicht implementierte Funktionen klar als geplant oder optional kennzeichnen.

Wenn später eine umfangreichere Dokumentation entsteht, soll jedes Thema einen klaren primären Ort erhalten, beispielsweise:

```text
README.md              Produktziel und Einstieg
docs/API.md            HTTP-API und Datenformate
docs/DATA_MODEL.md     JSON-Modell und Invarianten
docs/DEVELOPMENT.md    Entwicklungsbetrieb und Tests
docs/OPERATOR.md       Bedienung am Wettkampftag
```

Keine Dokumentationsstruktur nur vorsorglich anlegen. Dateien erst erstellen, wenn der Inhalt tatsächlich benötigt wird.

## README

Die README ist die öffentliche Einstiegsseite für Anwender, Interessenten und
Mitwirkende; Vertiefendes steht in `docs/`.

- Nutzen vor technischen Details. Gliederung und Überschriften passend zum
  Produkt wählen.
- Nur tatsächlich vorhandene Funktionen und Befehle als verfügbar
  beschreiben; Erprobtes und Geplantes getrennt kennzeichnen.
- Einen Entwicklungsstatus nur nennen, wenn er nachvollziehbar belegt ist:
  **Konzept** (keine nutzbare Implementierung), **In Entwicklung**
  (begonnen, eventuell noch nicht installierbar; nennen, was funktioniert und
  wie man es ausprobiert), **Im Praxistest** (bei mindestens einem realen
  Einsatz betreut erprobt, datierter Beleg in `docs/`), **Im Einsatz**
  (wiederholt produktiv genutzt, Beleg in `docs/`), **Archiviert**. Fehlen
  Belege, die Aussage weglassen; Installations- und Upgradeprüfungen belegen
  keinen Praxiseinsatz.
- Nur verifizierte Informationen aufnehmen: Aussagen zuerst an Code und
  Dokumentation prüfen; was sich nicht bestätigen lässt, weglassen. Fehlende
  Dokumentation ist kein Beleg für eine fehlende Funktion.
- Einschränkungen nur nennen, wenn sie nachgewiesen und für Anwender relevant
  sind; keine vermuteten Risiken, vorsorglichen Warnhinweise oder künstlich
  offenen Fragen. Lieber kürzer und sachlich richtig als ausführlich mit
  Annahmen.
- Alles Notwendige steht in diesem Repository. Nicht auf nicht öffentliche
  Repositories als notwendige Quelle verweisen.
- Der Leitgedanke von RICHTER.PROJECTS, „Möglichkeiten schaffen.“, ist
  erkennbar, in eigenen Worten passend zum Produkt.
- Natürliches, sachliches Deutsch ohne Werbe- und Füllformeln; vorhandene
  Bilder und Beispiele erhalten.

## Verifikation

Änderungen mit den Prüfungen absichern, die zum betroffenen Bereich passen.

Für den MVP sind insbesondere Tests für folgende Fälle wichtig:

- JSON laden und speichern
- Wiederherstellung nach Neustart
- Paarung vor Spielbeginn ändern
- L/R-Zuordnung tauschen
- Score links erhöhen
- Score rechts erhöhen
- Score verringern
- Undo
- Abschnittspause, ihre Korrektur und Wechsel über mehr als zwei Abschnitte
- gespeicherter Legacy-Status `paused`: Laden, Live-Ausgabe als `live`, Weiterführen
  und Zurücksetzen; keine `pause`-/`resume`-Endpunkte
- direktes Wiederöffnen ohne Fortsetzen-Schritt
- Seitenwechsel bei vorhandenem Score
- Spiel beenden
- Wechsel zum nächsten Spiel
- `GET /api/v1/live`
- API-Ausgabe nach einem Seitenwechsel
- ungültige Zustandsübergänge

Eine zentrale Regression muss ausdrücklich getestet werden:

```text
Teilnehmer A hat 2 Punkte.
Teilnehmer B hat 1 Punkt.
Seitenwechsel.
```

Danach muss gelten:

```text
Teilnehmer A hat weiterhin 2 Punkte.
Teilnehmer B hat weiterhin 1 Punkt.
```

Nur ihre Darstellung auf `L` und `R` hat sich geändert.

## Abschluss eines Auftrags

Vor Abschluss:

- passende Tests ausführen
- relevante manuelle Prüfung durchführen, wenn die Änderung UI oder Bedienablauf betrifft
- JSON-Datei auf gültiges Format prüfen
- API-Beispiele gegen das tatsächliche Verhalten prüfen
- Diff prüfen
- Repository-Status prüfen
- nach bestandener Prüfung mergen und das Issue nach „Issues“ schließen oder mit dem offenen Rest stehen lassen

Im Abschlussbericht wahrheitsgemäß nennen:

- was geändert wurde
- welche Prüfungen tatsächlich ausgeführt wurden
- welche relevanten Schritte nicht ausgeführt wurden und warum
- bekannte offene Punkte innerhalb des beauftragten Scopes
