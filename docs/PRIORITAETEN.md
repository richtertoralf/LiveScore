# Prioritäten und Roadmap – LiveScore

**Stand 17.12.2026, geprüft an `main` `7b0d0e8` (Grundlage von Release 0.4.1).** Die Details, Umsetzung und Abnahme stehen in den GitHub-Issues. Ein offenes Issue ist nicht zwingend unerledigte Entwicklung.

Die Priorität steht nur hier, Issues tragen keine Prioritätslabels. P1 bis P3 bezeichnen das Betriebsrisiko (hoch, mittel, niedrig), nicht die Reihenfolge auf dieser Seite.

## 1. Bis 19.12.2026 – Feldeinsatz Weihnachtsboxen Döbeln

| Schritt | Issue | Ziel | Priorität | Stand |
|---|---|---|---|---|
| 1 | [#29](https://github.com/richtertoralf/LiveScore/issues/29) | Entwurf der öffentlichen Leseschnittstelle für Kampfplan, aktuellen Kampf und bestätigte Ergebnisse in `docs/API.md`; mit der externen Grafik abstimmen, bevor eine Seite baut; die heutige Live-Antwort nur verträglich erweitern | P1 | erledigt: mit der externen Grafik abgestimmt, gemergt mit [PR #36](https://github.com/richtertoralf/LiveScore/pull/36) |
| 2a | [#29](https://github.com/richtertoralf/LiveScore/issues/29) | Box-Daten zu Teilnehmern und Kämpfen als optionale, vom Sportprofil festgelegte Felder, nicht im allgemeinen Datenmodell; Leseschnittstelle umsetzen | P1 | erledigt: gemergt mit [PR #36](https://github.com/richtertoralf/LiveScore/pull/36), Version 0.3.0; Ende-zu-Ende-Probe mit der externen Grafik am 12.12. ohne Befund |
| 2b | [#33](https://github.com/richtertoralf/LiveScore/issues/33) | Listenimport, Korrekturen und Bedienung am Kampftag | P1 | umgesetzt: CSV-Import mit [PR #37](https://github.com/richtertoralf/LiveScore/pull/37), Kampfstatistik, Wiegedaten und Kampfreihenfolge mit [PR #59](https://github.com/richtertoralf/LiveScore/pull/59), Schnellstart, Kampfausfall und Kommentatorenansicht mit [PR #60](https://github.com/richtertoralf/LiveScore/pull/60); Praxissimulation am 16.12. bestanden. Offen bleiben der Helfertest nach der Kurzeinweisung und die Probe am Sendeweg (Abnahmebogen in #33, nachgeführt für den neuen Stand). |
| 2c | [#62](https://github.com/richtertoralf/LiveScore/issues/62) | Veranstaltungsangaben über GUI, JSON und CSV einheitlich bereitstellen | P1 | erledigt mit [PR #63](https://github.com/richtertoralf/LiveScore/pull/63): ein Veranstaltungsmodell, Ausgabe als `event` in Live und Spielplan; gemeinsamer Durchlauf mit der externen Grafik bestanden. Der Feldtest der Bedienung läuft in #33. |
| 2d | [#64](https://github.com/richtertoralf/LiveScore/issues/64) | Oberflächen für Bedienung, Kommentatoren und Verwaltung aufgabenorientiert und für alle Bildschirmgrößen; Ziel: eine Minute Einweisung | P1 | umgesetzt: Bedienung und Kommentatorenansicht mit [PR #67](https://github.com/richtertoralf/LiveScore/pull/67), Konfiguration sowie Import und Export mit [PR #70](https://github.com/richtertoralf/LiveScore/pull/70); alle Bedienknöpfe in sieben Auflösungen von 390 × 844 bis 3840 × 2160 ohne Scrollen, geprüft mit `tests/browser_layout_smoke.py`. Wieder geöffnet am 16.12.: Die Einrichtung folgte keinem linearen Ablauf (Import vor dem Sportprofil, Formulare offen) und nicht dem UI-Standard. Stufe 1 mit den Einrichtungsseiten als nummerierte Schritte mit Stand, Sportprofil zuerst beim Anlegen und gesperrten statt ausgeblendeten Admin-Funktionen mit [PR #74](https://github.com/richtertoralf/LiveScore/pull/74); Stufe 2 mit Bedienung, Kommentatorenansicht und Login, einheitlichem Kopfband und „LÄUFT“ statt „LIVE“ mit [PR #75](https://github.com/richtertoralf/LiveScore/pull/75); #13 ist damit geschlossen. Nach der ersten echten Einrichtung: Profil in einer Zeile wählen, kurze Importvorschau mit sichtbarem „Import übernehmen“ und einheitliches Kopfband mit [PR #80](https://github.com/richtertoralf/LiveScore/pull/80) und [PR #81](https://github.com/richtertoralf/LiveScore/pull/81). Ergänzung vom 16.12.: Der Bediener bereitet die ganze Veranstaltung selbst vor (anlegen, als neue importieren, Bibliotheksprofil übernehmen); Profilpflege, Ersetzen, Zurücksetzen und Benutzerverwaltung bleiben beim Admin; Browserablauf nur mit Bedienerkonto in `tests/browser_operator_smoke.py`. Offen: verständlichere Einrichtung im Detail und Box-Begriffe im Sprachmodus (mit #28). Bestätigungen der Bedienung als Fläche in der Spielkachel seit 0.4.1 ([#73](https://github.com/richtertoralf/LiveScore/issues/73)). Ob eine Minute Einweisung reicht, zeigt der Helfertest in #33. |
| 2e | [#65](https://github.com/richtertoralf/LiveScore/issues/65) | XLSX-Import und -Export auf Basis der CSV-Listen, sportartenübergreifend | P1 | umgesetzt: Arbeitsmappe mit [PR #68](https://github.com/richtertoralf/LiveScore/pull/68), Oberfläche und Bedienanleitung mit [PR #70](https://github.com/richtertoralf/LiveScore/pull/70); Generalprobe mit Wiegegewichten über die deutsche Arbeitsmappe und anschließendem Kampfabend bestanden. Neue Veranstaltung allein aus der Mappe einrichten (Profil beim Anlegen, Play Areas und Officials aus dem Spielplan, Standardfelder beim Upgrade) mit PR #71; Ergebnisarten und Funktionen für Bibliotheken aus 0.2.x mit PR #72. Offen: einmal in Microsoft Excel öffnen (Auswahllisten, Druckansicht); Lesen außerhalb des Event-Loops in [#69](https://github.com/richtertoralf/LiveScore/issues/69). |
| 3 | [#28](https://github.com/richtertoralf/LiveScore/issues/28) | nur die Box-Bezeichnungen: Gewichtsklasse, Kampfstatus, Siegart, Ringrichter/Punktrichter | P2 | Gewichtsklasse, Siegart, Ringrichter/Punktrichter mit Belegen auf `main`; für 0.4.1 mit [PR #88](https://github.com/richtertoralf/LiveScore/pull/88) alle belegten Bezeichnungen der Standardprofile, auch die Rundenpause; unbelegte tschechische Texte zur Prüfung in #28 |
| 4 | [#32](https://github.com/richtertoralf/LiveScore/issues/32) | entscheiden, ob der Einsatzstand ein Release mit Tag erhält | offen | erledigt: Release 0.3.0 am 12.12. als `v0.3.0` auf `7a970ec` veröffentlicht, mit den Verwaltungsbefehlen aus Abschnitt 2; 0.2.4 nachträglich als Tag `v0.2.4` auf `9ed7d0c`; 0.3.1 am 12.12. als `v0.3.1`. Der Stand für Döbeln ist `main` nach [PR #70](https://github.com/richtertoralf/LiveScore/pull/70) mit #59, #60, #63, #67 und #68; der Commit steht im Abnahmebogen in #33. Auf Auftrag des Betreibers vom 16.12. erhält der Einsatzstand mit den Oberflächen (#64), der Arbeitsmappe (#65) und den Bedienerrechten das Release 0.4.0 als `v0.4.0`; der Commit steht in `docs/DEVELOPMENT.md`. Neu ist die Abhängigkeit `openpyxl`, die `livescore --upgrade` installiert. Auf Auftrag vom 17.12. folgt Release 0.4.1 als `v0.4.1` mit #79, #73, #69 und den belegten Bezeichnungen aus #28; keine neue Abhängigkeit. |
| 5 | [#79](https://github.com/richtertoralf/LiveScore/issues/79) | ein Größensystem für alle Seiten, Farben direkt aus den Tokens, Rückfragen als Dialog der Seite | P2 | erledigt mit [PR #84](https://github.com/richtertoralf/LiveScore/pull/84) für 0.4.1; die Bedienung bleibt bildgleich |
| 6 | [#73](https://github.com/richtertoralf/LiveScore/issues/73) | Bestätigungen der Bedienung als zweiter Schritt in der Spielkachel statt Dialogfenster | P3 | erledigt mit [PR #87](https://github.com/richtertoralf/LiveScore/pull/87) für 0.4.1; Zurücksetzen verlangt die Phrase RESET |
| 7 | [#69](https://github.com/richtertoralf/LiveScore/issues/69) | Arbeitsmappe außerhalb des Event-Loops lesen; realistische Mappen brauchen 0,2 s, präparierte an den Grenzen bis etwa 4 s | P3 | erledigt mit [PR #86](https://github.com/richtertoralf/LiveScore/pull/86) für 0.4.1; ein Test belegt, dass die Live-Ausgabe während des Lesens antwortet |

Der Operator bearbeitet und importiert Teilnehmer und Spiele unter „Einrichtung“ im Kopfband. Für die native Döbelner Datei enthält das Veranstaltungsprofil die vier optionalen Kampfzahlen, gemeldetes Gewicht und Wiegegewicht. Der Bedienablauf berücksichtigt Kampfnummern und Platzhalterzeiten. Details und Nachweise zum Feldeinsatz stehen in [#33](https://github.com/richtertoralf/LiveScore/issues/33); die Darstellung verantwortet die externe Grafik.

Abgrenzung: LiveScore führt keine Uhr und gibt keine Kampfzeit weiter ([Entscheidung](issues/issue-match-clock.md)). Runde und Status kommen aus LiveScore.

Termine:

- 12.12.: Ende-zu-Ende-Probe mit der externen Grafik, für LiveScore ohne Befund.
- 15.12.: Die reale Meldeliste mit 22 Ansetzungen und 44 Teilnehmern wurde lokal vollständig im Browser importiert und geprüft; sie liegt nicht im Repository. Gemeinsamer Integrationstest mit der externen Grafik mit synthetischen Daten bestanden.
- 16.12.: [PR #60](https://github.com/richtertoralf/LiveScore/pull/60) und [PR #63](https://github.com/richtertoralf/LiveScore/pull/63) gemergt, `main` `dfa35cd`; je 257 Tests auf Ubuntu 24.04 und 26.04 bestanden; Upgrade ab 0.3.1 an `ede2e55` isoliert geprüft.
- 16.12.: [PR #67](https://github.com/richtertoralf/LiveScore/pull/67) und [PR #68](https://github.com/richtertoralf/LiveScore/pull/68) gemergt, `main` `a7909dd`; 257 bzw. 272 Tests auf Ubuntu 24.04 und 26.04 bestanden. Teil 2 der Oberflächen mit [PR #70](https://github.com/richtertoralf/LiveScore/pull/70).
- 16.12.: [PR #74](https://github.com/richtertoralf/LiveScore/pull/74) bis [PR #82](https://github.com/richtertoralf/LiveScore/pull/82) gemergt: Oberflächen nach UI-Standard, Einrichtung nach der ersten echten Einrichtung vereinfacht, Bediener richtet Veranstaltungen selbst ein (#64), Profilübernahme abgesichert (#61). Release 0.4.0.
- 17.12.: [PR #84](https://github.com/richtertoralf/LiveScore/pull/84) bis [PR #89](https://github.com/richtertoralf/LiveScore/pull/89) gemergt: ein Größensystem für alle Seiten (#79), Bestätigungen in der Spielkachel (#73), Arbeitsmappe außerhalb des Event-Loops (#69), belegte Bezeichnungen der Standardprofile (#28). Release 0.4.1.
- 17.12.: Probe am Sendeweg und Helfertest nach dem Abnahmebogen in [#33](https://github.com/richtertoralf/LiveScore/issues/33).
- 19.12.: Abgleich mit dem offiziellen Kampfplan um 17:30; die Vorkämpfe ab 18:15 sind der technische Test.

Entscheidung vom 16.12.2026: Die Oberflächen (#64) und der XLSX-Import und -Export (#65) kommen ausdrücklich noch vor dem Einsatz. Routen, öffentliche Antworten und das Persistenzformat bleiben dabei unverändert; `dfa35cd` bleibt der geprüfte Rückfallstand. Ausnahme vom 16.12.: Die Untersuchung zu #61 ist freigegeben, soweit sie die Profilübernahme durch Bediener (#64) betrifft. Ergebnis: Übernahmen verlieren keine Daten (unverträgliche Profile ändern nichts), die Kampfstatistik behält 0 und fehlende Werte auf allen Wegen, Geburtsdaten und Zeitstatus bleiben fest privat. Neu vor dem Einsatz: Eine Übernahme durch den Bediener macht kein privates Feld öffentlich und ist während eines Kampfes gesperrt; `event.sport` ist als Anzeigetext dokumentiert. Der Umbau der ID-gebundenen Regeln bleibt nach dem Einsatz.

Entscheidung vom 17.12.2026: Der Betreiber hat Version 0.4.1 vor der nächsten Produktion beauftragt. Sie enthält das einheitliche Größensystem (#79), die Bestätigungen als zweiten Schritt in der Spielkachel (#73), das Lesen der Arbeitsmappe außerhalb des Event-Loops (#69) und die Bezeichnungen aus #28, soweit Quellen sie belegen. Zurückgestellt bleibt nur der Umbau aus #61: ID-gebundene Regeln, die bestätigte Uhrzeit am Spiel und `event.sport` als Kennung.

Vor dem Einsatz gelten die Prüfungen aus `AGENTS.md`, auch der Nachweis für Ubuntu 26.04 mit Python 3.14.

## 2. Danach – Betrieb und Verwaltung

Die Reihenfolge vom 15.11.2026 bleibt unverändert. #14, #6, #15 und #11 sind seit dem 12.12.2026 auf `main` und gehören zu 0.3.0. #51 und #52 hat der Betreiber am 12.12.2026 mit P3 für 0.3.1 beauftragt, sofort und nicht erst nach Döbeln; beide sind seit demselben Tag auf `main`. 0.3.1 ist am 12.12.2026 als `v0.3.1` auf `10384d5` veröffentlicht.

| Issue | Ziel | Priorität | Stand |
|---|---|---|---|
| [#14](https://github.com/richtertoralf/LiveScore/issues/14) | Purge sicher gestalten | P2 | erledigt mit [PR #43](https://github.com/richtertoralf/LiveScore/pull/43) |
| [#6](https://github.com/richtertoralf/LiveScore/issues/6) | Lesende Konfigurationsprüfung, `--help`, `--uninstall` im Kommando | P3 | erledigt mit [PR #44](https://github.com/richtertoralf/LiveScore/pull/44) |
| [#15](https://github.com/richtertoralf/LiveScore/issues/15) | Upgrade aus Installationsbranch | P3 | erledigt mit [PR #46](https://github.com/richtertoralf/LiveScore/pull/46) |
| [#11](https://github.com/richtertoralf/LiveScore/issues/11) | Backup-Aufbewahrung begrenzen | P3 | erledigt mit [PR #47](https://github.com/richtertoralf/LiveScore/pull/47) |
| [#51](https://github.com/richtertoralf/LiveScore/issues/51) | `--status` nennt alle Adressen, auch über Bridges | P3 | erledigt mit [PR #54](https://github.com/richtertoralf/LiveScore/pull/54), Version 0.3.1 |
| [#52](https://github.com/richtertoralf/LiveScore/issues/52) | Laufender Softwarestand mit Commit und Branch | P3 | erledigt mit [PR #55](https://github.com/richtertoralf/LiveScore/pull/55), Version 0.3.1 |

## 3. Später / Wartung

| Issue | Ziel | Priorität |
|---|---|---|
| [#28](https://github.com/richtertoralf/LiveScore/issues/28) | übrige Bezeichnungen ohne Beleg: Pause bei Showdown, Rolle der Offiziellen im Tischtennis, Prüfung tschechischer Texte | P3 |
| [#61](https://github.com/richtertoralf/LiveScore/issues/61) | Regeln an festen Profilfeld-IDs als Eigenschaften der Felddefinitionen; bestätigte Uhrzeit am Spiel statt in `time_status`; `event.sport` gegebenenfalls versioniert als Kennung; Profile im JSON-Import für Bediener; nach Döbeln (Untersuchung und Schutzregeln für Bediener am 16.12. erledigt) | noch nicht festgelegt |

## Weitere offene Issues

[Alle offenen Issues](https://github.com/richtertoralf/LiveScore/issues?q=is%3Aissue%20is%3Aopen). Zurückgestellte oder schon teilweise erledigte Aufgaben vor Beauftragung prüfen.

## Pflege

Bei neuen Entscheidungen Reihenfolge und Status hier aktualisieren, ohne Issue-Inhalte zu duplizieren. **So einfach wie möglich, so robust wie nötig.**
