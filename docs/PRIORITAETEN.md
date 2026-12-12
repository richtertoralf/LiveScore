# Prioritäten und Roadmap – LiveScore

**Stand: 12.12.2026, geprüft an `main` `1e7f9dd` und den offenen Pull Requests. Betreiberpriorisierung.** Die Details, Umsetzung und Abnahme stehen in den GitHub-Issues. Ein offenes Issue ist nicht zwingend unerledigte Entwicklung.

Die Priorität steht nur hier, Issues tragen keine Prioritätslabels. P1 bis P3 bezeichnen das Betriebsrisiko (hoch, mittel, niedrig), nicht die Reihenfolge auf dieser Seite.

## 1. Bis 19.12.2026 – Feldeinsatz Weihnachtsboxen Döbeln

| Schritt | Issue | Ziel | Priorität | Stand |
|---|---|---|---|---|
| 1 | [#29](https://github.com/richtertoralf/LiveScore/issues/29) | Entwurf der öffentlichen Leseschnittstelle für Kampfplan, aktuellen Kampf und bestätigte Ergebnisse in `docs/API.md`; mit der externen Grafik abstimmen, bevor eine Seite baut; die heutige Live-Antwort nur verträglich erweitern | P1 | Entwurf mit der externen Grafik abgestimmt; enthalten in [PR #36](https://github.com/richtertoralf/LiveScore/pull/36) |
| 2a | [#29](https://github.com/richtertoralf/LiveScore/issues/29) | Box-Daten zu Teilnehmern und Kämpfen als optionale, vom Sportprofil festgelegte Felder, nicht im allgemeinen Datenmodell; Leseschnittstelle umsetzen | P1 | umgesetzt in [PR #36](https://github.com/richtertoralf/LiveScore/pull/36), Version 0.3.0; Prüfung und Merge offen |
| 2b | [#33](https://github.com/richtertoralf/LiveScore/issues/33) | CSV-Import für Teilnehmer und Ansetzungen, auch durch den Operator; parallel zu 2a, hängt nur am Datenmodell | P1 | umgesetzt in [PR #37](https://github.com/richtertoralf/LiveScore/pull/37), baut auf PR #36 auf; Prüfung und Merge offen |
| 3 | [#28](https://github.com/richtertoralf/LiveScore/issues/28) | nur die Box-Bezeichnungen: Gewichtsklasse, Kampfstatus, Siegart, Ringrichter/Punktrichter | P2 | Gewichtsklasse, Siegart, Ringrichter/Punktrichter mit Belegen in PR #36; unbelegte tschechische Texte zur Prüfung in #28 |
| 4 | [#32](https://github.com/richtertoralf/LiveScore/issues/32) | entscheiden, ob der Einsatzstand ein Release mit Tag erhält | offen | Entscheidung offen |

Auf `main` vorhanden: Der Operator bearbeitet Teilnehmer und Spiele unter `/config`, erreichbar über die Kopfleiste. CSV-Import und Box-Felder kommen mit PR #36 und #37; bis zu deren Merge fehlen sie auf `main`. Die Abhängigkeiten zu anderen Repositories stehen in #29 und #33.

Abgrenzung: LiveScore führt keine Uhr und gibt keine Kampfzeit weiter ([Entscheidung](issues/issue-match-clock.md)). Runde und Status kommen aus LiveScore.

Termine:

- ab 13.12.: Die reale Meldeliste liegt vor. Sie wird nur lokal geprüft und nicht committet.
- möglichst 17./18.12.: Ende-zu-Ende-Probe mit der externen Grafik, mit synthetischen Daten.
- 19.12.: Abgleich mit dem offiziellen Kampfplan um 17:30; die Vorkämpfe ab 18:15 sind der technische Test.

Vor dem Einsatz gelten die Prüfungen aus `AGENTS.md`, auch der Nachweis für Ubuntu 26.04 mit Python 3.14.

## 2. Danach – Betrieb und Verwaltung

Die Reihenfolge vom 15.11.2026 bleibt unverändert.

| Issue | Ziel | Priorität |
|---|---|---|
| [#14](https://github.com/richtertoralf/LiveScore/issues/14) | Purge sicher gestalten | P2 |
| [#6](https://github.com/richtertoralf/LiveScore/issues/6) | Lesende Konfigurationsprüfung, `--help`, `--uninstall` im Kommando | P3 |
| [#15](https://github.com/richtertoralf/LiveScore/issues/15) | Upgrade aus Installationsbranch | P3 |
| [#11](https://github.com/richtertoralf/LiveScore/issues/11) | Backup-Aufbewahrung begrenzen | P3 |

## 3. Später / Wartung

| Issue | Ziel | Priorität |
|---|---|---|
| [#13](https://github.com/richtertoralf/LiveScore/issues/13) | UI-Standard; nicht mit den Änderungen für Döbeln koppeln | P3 |
| [#28](https://github.com/richtertoralf/LiveScore/issues/28) | übrige Bezeichnungen nach den Regelwerken; Rolle der Offiziellen je Sportart | P3 |

## Weitere offene Issues

[Alle offenen Issues](https://github.com/richtertoralf/LiveScore/issues?q=is%3Aissue%20is%3Aopen). Zurückgestellte oder schon teilweise erledigte Aufgaben vor Beauftragung prüfen.

## Pflege

Bei neuen Entscheidungen Reihenfolge und Status hier aktualisieren, ohne Issue-Inhalte zu duplizieren. Die Priorität bedeutet keine automatische Implementierungsfreigabe. **So einfach wie möglich, so robust wie nötig.**
