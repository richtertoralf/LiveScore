# HTTP- und WebSocket-API

## Öffentliche Live-Daten

`GET /api/v1/live` ist ohne Anmeldung verfügbar und liefert eine konsistente,
für Grafiken aufbereitete Momentaufnahme. Polling, etwa einmal pro Sekunde,
genügt; Antworten tragen `Cache-Control: no-store`.

```sh
curl --fail http://localhost:8730/api/v1/live
```

Die API entscheidet anhand der Veranstaltungskonfiguration, welche Daten vorgesehen
sind. Sie berechnet weder Gewinner noch Sportregeln und steuert kein SHOW/HIDE im
Grafiksystem. Kein Verbraucher muss einen Sportnamen auswerten, Seitenwechsel
nachbauen oder Punkte früherer Sätze zum Gesamtstand addieren.

## Antwortformat

| Feld | Bedeutung |
|---|---|
| `source` | Verfügbarkeit und Kontext der konsistenten Serverantwort |
| `source.available` | `true` bei einer erfolgreich gelieferten Momentaufnahme; keine Aussage über einen externen Dienst |
| `source.instance_id` | Kennung des Serverstarts; ändert sich beim Neustart |
| `source.revision` | Monotoner Änderungszähler innerhalb dieses Serverstarts, auch bei Veranstaltungswechseln |
| `source.event_id` | Aktive Veranstaltungs-ID, sonst `null` |
| `source.selection_token` | Auswahlkennung; ändert sich auch bei Wechsel A → B → A und Ersetzen/Zurücksetzen der Veranstaltung |
| `revision` | Persistente Revision der aktiven Veranstaltung; kann beim Wechsel sinken |
| `event` | [Öffentliche Veranstaltungsangaben](#veranstaltungsangaben), ohne aktive Veranstaltung `null` |
| `status` | `idle`, `scheduled`, `ready`, `live` oder `finished` |
| `pairing_confirmed` | Ob eine Paarung und ihre Bildschirmseiten bestätigt sind |
| `match_id`, `play_area` | Ausgewähltes Spiel und aufgelöste Wettkampffläche; ohne Auswahl `null` |
| `order` | Kampf- bzw. Spielnummer des ausgewählten Spiels, sonst `null` |
| `fields` | Öffentliche Werte der Spielfelder aus dem Profil, etwa Gewichtsklasse; ohne Auswahl `null` |
| `result` | Bestätigtes Ergebnis des beendeten Spiels (siehe [Ergebnis](#ergebnis)), sonst `null` |
| `sport_profile` | Effektive Profilkonfiguration mit sämtlichen DE/EN/CS-Texten und Counterdefinitionen |
| `display` | Welche Informationen zur Darstellung vorgesehen sind |
| `left`, `right` | Bestätigte Teilnehmer, bereits den Bildschirmseiten zugeordnet; sonst `null` |
| `period`, `period_info` | Aktueller Abschnitt und fertig beschrifteter Abschnitts-/Pausenzustand |
| `stage`, `round` | Turnierphase und Spielplangruppe/-runde als `{code, name, label_en}`, sonst `null` |
| `officials` | Aufgelöste Officials in Spielplanreihenfolge, bei aktivierter Funktion; sonst `null` |

Ein Serverstart mit aktiver Veranstaltung ohne explizites Profil verwendet das
Standardmodell: fortlaufender Score mit ±1, ein Abschnitt, keine Zähler oder festen
Rollen, kein Satzstand. Das effektive `sport_profile` beschreibt diesen generischen
Fall ebenfalls. Ohne aktive Veranstaltung sind `sport_profile` und `display` `null`,
der Status ist `idle`.

### Veranstaltungsangaben

`GET /api/v1/live` und `GET /api/v1/schedule` liefern dasselbe Objekt `event`.
Die Angaben erscheinen bereits vor der Freigabe des Spielplans. Bei Quellenwechsel
die Auswahl in `source` beachten. Ältere Server können den Schlüssel ganz auslassen.

| Feld in `event` | Bedeutung |
|---|---|
| `name`, `location` | Titel und Ort |
| `date_from`, `date_to` | ISO-Kalendertage. Gleiche Werte stehen für einen Veranstaltungstag. |
| `start_time`, `timezone` | Ortszeit am ersten Tag in `HH:MM`, optionale IANA-Zeitzone, jeweils `null` bei fehlender Angabe |
| `sport` | Anzeigetext: die Sportart der Veranstaltung als freier Text (etwa „Boxen“ aus der Arbeitsmappe), ersatzweise die Kennung des Profils gemäß [Datenmodell](DATA_MODEL.md#angaben-zur-veranstaltung). Nicht maschinell auswerten; die Kennung steht in `sport_profile.sport` |
| `organizer` | Veranstalter |
| `logo_path`, `organizer_logo_path` | Verweise auf das Veranstaltungs- und das Veranstalterlogo |

Für Event Info übernimmt die Grafik Titel, Ort und Datum der gewählten Quelle.
Die manuelle Eingabe beim Verbraucher hat je Feld Vorrang. Beim Leeren gilt wieder
der Quellenwert. Fehlende Angaben bleiben leer, auch wenn eine andere Quelle
ausgewählt ist. Weitere Angaben stehen für Leser bereit.

Die Daten unter `event` gelten für die aktive Veranstaltung, auch ohne
ausgewähltes Spiel. Datum und Enddatum verwenden ISO-Datumsangaben. Leere Strings
bei optionalen Texten bedeuten, dass der Eintrag fehlt. LiveScore lädt keine
Logos. Damit ein Grafiksystem ein Logo laden kann, muss der
Pfad oder die Adresse von dort erreichbar sein.

### Funktionen und Beschriftungen

| Profil-/Anzeigefeld | Bedeutung |
|---|---|
| `display.score` | Score vorgesehen; `false` bedeutet ausdrücklich keine Score-Anzeige |
| `display.score_mode` | `none`, `total` (fortlaufend) oder `period` (aktuelle Abschnittspunkte) |
| `display.sets` | Gewonnene Sätze zusätzlich vorgesehen |
| `display.counters` | IDs der aktivierten und relevanten Counter |
| `display.details`, `display.officials` | Spielplanmetadaten beziehungsweise Officials zur Anzeige vorgesehen |
| `sport_profile.score_steps` | Manuelle Plus-/Minus-Schritte, beispielsweise `[1, 2]` |
| `sport_profile.periods` | Konfigurierte maximale Abschnittszahl, kein automatisch auszuspielendes Format |
| `sport_profile.translations` | Für `de`, `en`, `cs`: `name`, `period_label`, `break_label`, `score_label`, `sets_label`, `hint` |
| `sport_profile.roles` | Feste Rollen für `participant_1` / `participant_2`, mit stabiler `id` und `labels` in DE/EN/CS |
| `sport_profile.counters` | Definitionen mit stabiler `id`, `enabled`, `reset_each_period`, optionalen Schwellen und dreisprachigen Texten |
| `sport_profile.fields` | Öffentliche Felddefinitionen (siehe [Profilfelder](#profilfelder-siegarten-und-funktionen)) |
| `sport_profile.result_methods`, `sport_profile.official_roles` | Mögliche Siegarten und Funktionen der Officials als `{id, labels}` |
| `sport_profile.match_term` | Wortwahl der LiveScore-Seiten: `match` (Spiel) oder `bout` (Kampf, etwa beim Boxen); fehlend bedeutet `match`. Steuert keine Logik |

Alle konfigurierten Counterdefinitionen werden geliefert, auch deaktivierte. Nur
aktivierte Counter stehen in `display.counters` und in den aktuellen Teilnehmerwerten.
`warning_at`/`critical_at` sind Anzeigegrenzen, keine Wertbegrenzungen. Die Countertexte
stehen unter `translations.<sprache>.label`, `.warning_label`, `.critical_label`.
Leere Bestandsübersetzungen erhalten beim Lesen einen Fallback, ohne die Datei umzuschreiben.
`sport` und `ruleset` sind beschreibende Metadaten und wählen keine Programmfunktion.

### Teilnehmerwerte

Jede Seite enthält `id`, `name`, `short_name`, `country_code`, `club`, `score`, `sets_won`,
`period_scores`, `counters`, `counter_states`, `role` und `fields`.

- `score`: Nichtnegative Zahl, wenn Punkteerfassung vorgesehen und die Paarung
  bestätigt ist. Bei `total` der Gesamtstand, bei `period` ausschließlich die Punkte
  des aktuellen Abschnitts. Bei `none` ausdrücklich `null`.
- `sets_won`: Separater, manuell erfasster Satzstand. Bei deaktivierter Funktion
  `null`; bei aktiviertem Profil und noch fehlendem importierten Wert ebenfalls
  `null`. Vorbereitung eines neuen Spiels legt echte Nullwerte an.
- `period_scores`: Nur bei `period` eine Historie wie `{"1": 11, "2": 3}`;
  nummerierte Abschnitte einschließlich des aktuellen. In anderen Modi `null`.
- `counters`: Aktuelle Werte der aktivierten Counter, etwa `{"team_fouls": 0}`.
  Nicht konfigurierte oder ausgeblendete Counter fehlen. Ohne aktivierte Counter `{}`.
- `counter_states`: Je aktivierter Counter `normal`, `warning` oder `critical`;
  `critical` hat Vorrang. Die zugehörigen Hinweise liefert das Profil.
- `role`: `{id, labels}` für die feste Teilnehmerrolle oder `null`. Die ID kann
  beispielsweise `red` oder `blue` sein; sie wählt keine Backend-Logik.
- `club`: Verein bzw. Team, sonst `""`.
- `fields`: Öffentliche Werte der Teilnehmerfelder (`target: participant`) und der
  kampfbezogenen Teilnehmerfelder (`target: match_participant`), etwa das Wiegegewicht
  in diesem Kampf. Unbekannte Werte fehlen; sie werden nicht als `0` oder `""` geliefert.
  Ohne Profilfelder `{}`.

Teilnehmernamen werden nicht übersetzt. Fehlende Kurznamen und Länder sind `""`;
Länder sind zweistellige Codes wie `CZ` oder `DE`. Logos und grafische Farben sind
keine Vorgaben der Live-API.

Ein Seitenwechsel vertauscht ausschließlich `left` und `right`. Punkte, Satzgewinne,
Historien, Länder, Feldwerte und feste Rollen bleiben beim jeweiligen Teilnehmer. Die Rolle
wird über die Paarung vergeben, nicht über die Bildschirmposition. Im Standardboxprofil
gehört Teilnehmer 1 zur roten und Teilnehmer 2 zur blauen Ecke; die Oberfläche zeigt
bei Paarungsauswahl diese Rollenbezeichnungen.

### Abschnitte und Zustände

`period_info` enthält `number`, `total`, `intermission`, `code`, `labels`,
`period_labels` und `label_en`. `number` entspricht `period`; `total` ist die
konfigurierte Abschnittszahl. `period_labels` beschriftet stets den aktuellen
Abschnitt, etwa `{"de":"2. Runde","en":"Round 2","cs":"2. Kolo"}`.
`labels` enthält während der Pause stattdessen die Pausenbezeichnung; `label_en`
ist identisch mit `labels.en`. Der Renderer wählt seine Sprache selbst.

| Zustand | Abschnittscode / Bedeutung |
|---|---|
| `idle` | Kein ausgewähltes Spiel; `period_info`, `period`, `left`, `right` sind `null` |
| `scheduled` | Paarung unbestätigt, `pairing_confirmed: false`, Seiten `null`, Code `not_started` |
| `ready` | Paarung bestätigt, echte Anfangswerte vorhanden, Code `not_started` |
| `live` | Laufender Abschnitt: `period_n` |
| `live` mit `intermission: true` | Pause nach Abschnitt n: `intermission_after_n` |
| `finished` | Bestätigte Daten bleiben sichtbar; Code `finished` |

Abschnittspausen sind ausschließlich Pausen zwischen zwei Abschnitten. Der nächste
Abschnitt beendet die Pause. Wiederöffnen liefert sofort `live` und erhält Daten;
Zurücksetzen liefert `scheduled`, unbestätigte Paarung und keine Seitenwerte.
Alte gespeicherte `paused`-Zustände werden beim Lesen als laufender Wettkampf
aufbereitet; eine Abschnittspause wird nur durch `intermission` gekennzeichnet.

### Verfügbarkeit und Änderungserkennung

| Situation | Erkennung |
|---|---|
| Funktion deaktiviert | `display`-Flag ist `false` bzw. ID fehlt; entsprechende optionale Werte sind `null` oder Counterwerte fehlen |
| Funktion aktiviert, noch ohne Daten | Flag ist aktiv, Wert `null`; beispielsweise importierter, noch nicht erfasster Satzstand |
| Gültiger Nullwert | Zahl `0`, beispielsweise echter Torstand von 0:0 |
| Noch keine bestätigte Paarung | `pairing_confirmed: false`, `left/right: null`, auch bei bereits bekannten geplanten Teilnehmern |
| Keine Veranstaltungs-/Spielauswahl | `source.event_id: null` beziehungsweise `match_id: null`, `status: idle` |
| Verbindung/Datenquelle nicht erreichbar | Transportfehler oder nicht erfolgreiche HTTP-Antwort; keine gültige neue Momentaufnahme |

Bei einem Transportfehler niemals aus einer alten oder leeren Antwort 0:0 ableiten.
Ein Verbraucher kann den letzten bestätigten Stand behalten und selbst einen
Verbindungsstatus anzeigen. LiveScore kann bei Nichterreichbarkeit keine HTTP-Antwort
mit `available: false` senden.

Für Änderungen und das Verwerfen verspäteter Antworten `source.instance_id` und
`source.revision` gemeinsam auswerten. Eine neue Instanz ist ein neuer Stream;
innerhalb derselben Instanz ältere Revisionen verwerfen. `source.event_id` und
`source.selection_token` unterscheiden Veranstaltungswechsel und neu geladene Daten.
Profilpflege, Paarung, Punkte, Rollen, Abschnitte, Zurücksetzen und Wiederöffnen
ändern die Revision. Weder Spielstart noch Abschnittswechsel löst eine externe
Grafikaktion aus.

Bei deaktivierten Spielplanangaben sind `stage` und `round` `null`; bei deaktivierten
Officials ist `officials` `null`. Bei aktivierten Officials ohne Zuordnung ist die
Liste `[]`. Officials enthalten `id`, `name`, `country_code`, `position`, `role`,
`role_label_en` und `role_labels` (DE/EN/CS). `role` ist die im Spiel zugeordnete
Funktion aus `sport_profile.official_roles`, etwa `judge`; ohne Zuordnung `referee`.
Legt das Profil keine Funktion `referee` fest, lauten die Bezeichnungen
Schiedsrichter / Referee / Rozhodčí. `role_label_en` ist identisch mit
`role_labels.en`. `position` bezeichnet die Listenreihenfolge, keine abgeleitete Funktion.

Für Phasen und Runden bleiben bekannte Spielplanbegriffe mit Code/Englisch aufbereitet:
„Gruppenphase“ → `group_stage`, „Gruppe A“ → `group_a`, „Play-Offs“ → `play_offs`,
„semi final #1“ → `semi_final_1`, „bronze medal match“ → `bronze_medal_match` usw.
Bei eigenen Bezeichnungen ist `name` vorhanden, aber `code`/`label_en` können `null`
sein. Explizite `stage_label` und `round_label` ersetzen den englischen Fallback.

## Vollständige Beispielantworten

Die folgenden eigenständigen Beispielantworten werden gegen die Implementierung
geprüft; es sind keine realen Wettkampfergebnisse. Die UUIDs unter
`source` sind Beispielwerte und werden vom laufenden Server erzeugt. Das erste Beispiel
entspricht Auswahl, Vorbereitung, Start und drei Score-Aktionen mit der Prag-Datei.

<details>
<summary>Blindenfußball mit Teamfouls</summary>

```json
{
  "status": "live",
  "revision": 6,
  "event": {
    "name": "13th Cup of Central Europe Cities 2026",
    "date_from": "2026-10-03",
    "date_to": "2026-10-04",
    "location": "U Parku 140/3, Březiněves, Tschechien",
    "logo_path": "",
    "sport": "blind_football",
    "organizer": "",
    "start_time": null,
    "timezone": null,
    "organizer_logo_path": ""
  },
  "match_id": "match-001",
  "order": null,
  "fields": {},
  "result": null,
  "play_area": {
    "id": "field-1",
    "label": "Field 1"
  },
  "left": {
    "id": "bsc-praha",
    "name": "BSC Praha",
    "short_name": "BSC",
    "country_code": "CZ",
    "club": "",
    "score": 2,
    "counters": {
      "team_fouls": 0
    },
    "counter_states": {
      "team_fouls": "normal"
    },
    "sets_won": null,
    "period_scores": null,
    "role": null,
    "fields": {}
  },
  "right": {
    "id": "fc-ingolstadt-04",
    "name": "FC Ingolstadt 04",
    "short_name": "FCI",
    "country_code": "DE",
    "club": "",
    "score": 1,
    "counters": {
      "team_fouls": 0
    },
    "counter_states": {
      "team_fouls": "normal"
    },
    "sets_won": null,
    "period_scores": null,
    "role": null,
    "fields": {}
  },
  "officials": [
    {
      "country_code": "ES",
      "id": "luis-ramon-perez-macias",
      "name": "Luis Ramon Pérez Macias",
      "position": 1,
      "role": "referee",
      "role_label_en": "Referee",
      "role_labels": {
        "de": "Schiedsrichter",
        "en": "Referee",
        "cs": "Rozhodčí"
      }
    },
    {
      "country_code": "DE",
      "id": "bennet-kruekemeier",
      "name": "Bennet Krükemeier",
      "position": 2,
      "role": "referee",
      "role_label_en": "Referee",
      "role_labels": {
        "de": "Schiedsrichter",
        "en": "Referee",
        "cs": "Rozhodčí"
      }
    },
    {
      "country_code": "ES",
      "id": "juan-carlos-paule",
      "name": "Juan Carlos Paule",
      "position": 3,
      "role": "referee",
      "role_label_en": "Referee",
      "role_labels": {
        "de": "Schiedsrichter",
        "en": "Referee",
        "cs": "Rozhodčí"
      }
    }
  ],
  "period": 1,
  "period_info": {
    "number": 1,
    "total": 2,
    "intermission": false,
    "code": "period_1",
    "period_labels": {
      "de": "1. Halbzeit",
      "en": "Half 1",
      "cs": "1. Poločas"
    },
    "label_en": "Half 1",
    "labels": {
      "de": "1. Halbzeit",
      "en": "Half 1",
      "cs": "1. Poločas"
    }
  },
  "stage": {
    "code": "group_stage",
    "name": "Gruppenphase",
    "label_en": "Group stage"
  },
  "round": {
    "code": "group_a",
    "name": "Gruppe A",
    "label_en": "Group A"
  },
  "sport_profile": {
    "sport": "blind_football",
    "ruleset": "IBSA 2025-2029",
    "periods": 2,
    "period_label": "Halbzeit",
    "counters": [
      {
        "id": "team_fouls",
        "label": "Fouls",
        "scope": "participant",
        "reset_each_period": true,
        "enabled": true,
        "warning_at": 4,
        "critical_at": 5,
        "warning_label": "Nächstes Foul → Double Penalty",
        "critical_label": "Double Penalty",
        "translations": {
          "de": {
            "label": "Fouls",
            "warning_label": "Nächstes Foul → Double Penalty",
            "critical_label": "Double Penalty"
          },
          "en": {
            "label": "Fouls",
            "warning_label": "Next foul → Double Penalty",
            "critical_label": "Double Penalty"
          },
          "cs": {
            "label": "Fauly",
            "warning_label": "Další faul → druhý pokutový kop",
            "critical_label": "Druhý pokutový kop"
          }
        }
      }
    ],
    "translations": {
      "de": {
        "name": "blind_football",
        "period_label": "Halbzeit",
        "break_label": "Halbzeitpause",
        "hint": "",
        "score_label": "Tore",
        "sets_label": "Gewonnene Sätze"
      },
      "en": {
        "name": "blind_football",
        "period_label": "Half",
        "break_label": "Half-time",
        "hint": "",
        "score_label": "Tore",
        "sets_label": "Sets won"
      },
      "cs": {
        "name": "blind_football",
        "period_label": "Poločas",
        "break_label": "Poločasová přestávka",
        "hint": "",
        "score_label": "Tore",
        "sets_label": "Vyhrané sety"
      }
    },
    "score_mode": "total",
    "score_steps": [
      1
    ],
    "sets_enabled": false,
    "roles": {},
    "show_details": true,
    "show_officials": true,
    "fields": [],
    "result_methods": [],
    "official_roles": [],
    "match_term": "match"
  },
  "pairing_confirmed": true,
  "display": {
    "score": true,
    "score_mode": "total",
    "sets": false,
    "counters": [
      "team_fouls"
    ],
    "details": true,
    "officials": true
  },
  "source": {
    "available": true,
    "instance_id": "df46207c-b113-4efb-b4d9-2103c98e3f28",
    "revision": 6,
    "event_id": "prague-2026",
    "selection_token": "91ba2d69-83a5-4ef8-acec-5c94b92de77d"
  }
}
```

</details>

<details>
<summary>Boxen ohne Score, Runde 2</summary>

```json
{
  "status": "live",
  "revision": 6,
  "event": {
    "name": "13th Cup of Central Europe Cities 2026",
    "date_from": "2026-10-03",
    "date_to": "2026-10-04",
    "location": "U Parku 140/3, Březiněves, Tschechien",
    "logo_path": "",
    "sport": "boxing",
    "organizer": "",
    "start_time": null,
    "timezone": null,
    "organizer_logo_path": ""
  },
  "match_id": "match-001",
  "order": null,
  "fields": {},
  "result": null,
  "play_area": {
    "id": "field-1",
    "label": "Ring A"
  },
  "left": {
    "id": "alex-novak",
    "name": "Alex Novák",
    "short_name": "NOV",
    "country_code": "CZ",
    "club": "",
    "score": null,
    "counters": {},
    "counter_states": {},
    "sets_won": null,
    "period_scores": null,
    "role": {
      "id": "red",
      "labels": {
        "de": "Rote Ecke",
        "en": "Red corner",
        "cs": "Červený roh"
      }
    },
    "fields": {}
  },
  "right": {
    "id": "jan-svoboda",
    "name": "Jan Svoboda",
    "short_name": "SVO",
    "country_code": "CZ",
    "club": "",
    "score": null,
    "counters": {},
    "counter_states": {},
    "sets_won": null,
    "period_scores": null,
    "role": {
      "id": "blue",
      "labels": {
        "de": "Blaue Ecke",
        "en": "Blue corner",
        "cs": "Modrý roh"
      }
    },
    "fields": {}
  },
  "officials": null,
  "period": 2,
  "period_info": {
    "number": 2,
    "total": 3,
    "intermission": false,
    "code": "period_2",
    "period_labels": {
      "de": "2. Runde",
      "en": "Round 2",
      "cs": "2. Kolo"
    },
    "label_en": "Round 2",
    "labels": {
      "de": "2. Runde",
      "en": "Round 2",
      "cs": "2. Kolo"
    }
  },
  "stage": null,
  "round": null,
  "sport_profile": {
    "sport": "boxing",
    "ruleset": "",
    "periods": 3,
    "period_label": "Runde",
    "counters": [],
    "translations": {
      "de": {
        "name": "Boxen",
        "period_label": "Runde",
        "break_label": "Rundenpause",
        "hint": "",
        "score_label": "",
        "sets_label": "Gewonnene Sätze"
      },
      "en": {
        "name": "Boxing",
        "period_label": "Round",
        "break_label": "Rest period",
        "hint": "",
        "score_label": "",
        "sets_label": "Sets won"
      },
      "cs": {
        "name": "Box",
        "period_label": "Kolo",
        "break_label": "Minutová pauza mezi koly",
        "hint": "",
        "score_label": "",
        "sets_label": "Vyhrané sety"
      }
    },
    "score_mode": "none",
    "score_steps": [
      1
    ],
    "sets_enabled": false,
    "roles": {
      "participant_1": {
        "id": "red",
        "labels": {
          "de": "Rote Ecke",
          "en": "Red corner",
          "cs": "Červený roh"
        }
      },
      "participant_2": {
        "id": "blue",
        "labels": {
          "de": "Blaue Ecke",
          "en": "Blue corner",
          "cs": "Modrý roh"
        }
      }
    },
    "show_details": false,
    "show_officials": false,
    "fields": [],
    "result_methods": [],
    "official_roles": [],
    "match_term": "bout"
  },
  "pairing_confirmed": true,
  "display": {
    "score": false,
    "score_mode": "none",
    "sets": false,
    "counters": [],
    "details": false,
    "officials": false
  },
  "source": {
    "available": true,
    "instance_id": "9ade0c95-a7ba-59b6-85b2-462bd2eb8b0b",
    "revision": 6,
    "event_id": "boxing-demo",
    "selection_token": "11ab1bb9-dd89-59fc-89f3-5e66e9cda8d1"
  }
}
```

</details>

<details>
<summary>Fußball mit Torstand</summary>

```json
{
  "status": "live",
  "revision": 6,
  "event": {
    "name": "13th Cup of Central Europe Cities 2026",
    "date_from": "2026-10-03",
    "date_to": "2026-10-04",
    "location": "U Parku 140/3, Březiněves, Tschechien",
    "logo_path": "",
    "sport": "football",
    "organizer": "",
    "start_time": null,
    "timezone": null,
    "organizer_logo_path": ""
  },
  "match_id": "match-001",
  "order": null,
  "fields": {},
  "result": null,
  "play_area": {
    "id": "field-1",
    "label": "Field 1"
  },
  "left": {
    "id": "bsc-praha",
    "name": "BSC Praha",
    "short_name": "BSC",
    "country_code": "CZ",
    "club": "",
    "score": 2,
    "counters": {},
    "counter_states": {},
    "sets_won": null,
    "period_scores": null,
    "role": null,
    "fields": {}
  },
  "right": {
    "id": "fc-ingolstadt-04",
    "name": "FC Ingolstadt 04",
    "short_name": "FCI",
    "country_code": "DE",
    "club": "",
    "score": 1,
    "counters": {},
    "counter_states": {},
    "sets_won": null,
    "period_scores": null,
    "role": null,
    "fields": {}
  },
  "officials": [
    {
      "country_code": "ES",
      "id": "luis-ramon-perez-macias",
      "name": "Luis Ramon Pérez Macias",
      "position": 1,
      "role": "referee",
      "role_label_en": "Referee",
      "role_labels": {
        "de": "Schiedsrichter",
        "en": "Referee",
        "cs": "Rozhodčí"
      }
    },
    {
      "country_code": "DE",
      "id": "bennet-kruekemeier",
      "name": "Bennet Krükemeier",
      "position": 2,
      "role": "referee",
      "role_label_en": "Referee",
      "role_labels": {
        "de": "Schiedsrichter",
        "en": "Referee",
        "cs": "Rozhodčí"
      }
    },
    {
      "country_code": "ES",
      "id": "juan-carlos-paule",
      "name": "Juan Carlos Paule",
      "position": 3,
      "role": "referee",
      "role_label_en": "Referee",
      "role_labels": {
        "de": "Schiedsrichter",
        "en": "Referee",
        "cs": "Rozhodčí"
      }
    }
  ],
  "period": 1,
  "period_info": {
    "number": 1,
    "total": 2,
    "intermission": false,
    "code": "period_1",
    "period_labels": {
      "de": "1. Halbzeit",
      "en": "Half 1",
      "cs": "1. Poločas"
    },
    "label_en": "Half 1",
    "labels": {
      "de": "1. Halbzeit",
      "en": "Half 1",
      "cs": "1. Poločas"
    }
  },
  "stage": {
    "code": "group_stage",
    "name": "Gruppenphase",
    "label_en": "Group stage"
  },
  "round": {
    "code": "group_a",
    "name": "Gruppe A",
    "label_en": "Group A"
  },
  "sport_profile": {
    "sport": "football",
    "ruleset": "",
    "periods": 2,
    "period_label": "Halbzeit",
    "counters": [],
    "translations": {
      "de": {
        "name": "Fußball",
        "period_label": "Halbzeit",
        "break_label": "Halbzeitpause",
        "hint": "",
        "score_label": "Tore",
        "sets_label": "Gewonnene Sätze"
      },
      "en": {
        "name": "Football",
        "period_label": "Half",
        "break_label": "Half-time",
        "hint": "",
        "score_label": "Goals",
        "sets_label": "Sets won"
      },
      "cs": {
        "name": "Fotbal",
        "period_label": "Poločas",
        "break_label": "Poločasová přestávka",
        "hint": "",
        "score_label": "Góly",
        "sets_label": "Vyhrané sety"
      }
    },
    "score_mode": "total",
    "score_steps": [
      1
    ],
    "sets_enabled": false,
    "roles": {},
    "show_details": true,
    "show_officials": true,
    "fields": [],
    "result_methods": [],
    "official_roles": [],
    "match_term": "match"
  },
  "pairing_confirmed": true,
  "display": {
    "score": true,
    "score_mode": "total",
    "sets": false,
    "counters": [],
    "details": true,
    "officials": true
  },
  "source": {
    "available": true,
    "instance_id": "68dacc2e-fd14-5c47-a2fa-f94de70e0893",
    "revision": 6,
    "event_id": "football-demo",
    "selection_token": "16780a85-2451-52de-a922-1b86e65f745f"
  }
}
```

</details>

<details>
<summary>Tischtennis mit Punkten je Satz und gewonnenen Sätzen</summary>

```json
{
  "status": "live",
  "revision": 6,
  "event": {
    "name": "13th Cup of Central Europe Cities 2026",
    "date_from": "2026-10-03",
    "date_to": "2026-10-04",
    "location": "U Parku 140/3, Březiněves, Tschechien",
    "logo_path": "",
    "sport": "table-tennis",
    "organizer": "",
    "start_time": null,
    "timezone": null,
    "organizer_logo_path": ""
  },
  "match_id": "match-001",
  "order": null,
  "fields": {},
  "result": null,
  "play_area": {
    "id": "field-1",
    "label": "Table 1"
  },
  "left": {
    "id": "alex-novak",
    "name": "Alex Novák",
    "short_name": "NOV",
    "country_code": "CZ",
    "club": "",
    "score": 3,
    "counters": {},
    "counter_states": {},
    "sets_won": 1,
    "period_scores": {
      "1": 11,
      "2": 3
    },
    "role": null,
    "fields": {}
  },
  "right": {
    "id": "jan-svoboda",
    "name": "Jan Svoboda",
    "short_name": "SVO",
    "country_code": "CZ",
    "club": "",
    "score": 4,
    "counters": {},
    "counter_states": {},
    "sets_won": 0,
    "period_scores": {
      "1": 8,
      "2": 4
    },
    "role": null,
    "fields": {}
  },
  "officials": [
    {
      "country_code": "ES",
      "id": "luis-ramon-perez-macias",
      "name": "Luis Ramon Pérez Macias",
      "position": 1,
      "role": "referee",
      "role_label_en": "Umpire",
      "role_labels": {
        "de": "Schiedsrichter",
        "en": "Umpire",
        "cs": "rozhodčí"
      }
    },
    {
      "country_code": "DE",
      "id": "bennet-kruekemeier",
      "name": "Bennet Krükemeier",
      "position": 2,
      "role": "referee",
      "role_label_en": "Umpire",
      "role_labels": {
        "de": "Schiedsrichter",
        "en": "Umpire",
        "cs": "rozhodčí"
      }
    },
    {
      "country_code": "ES",
      "id": "juan-carlos-paule",
      "name": "Juan Carlos Paule",
      "position": 3,
      "role": "referee",
      "role_label_en": "Umpire",
      "role_labels": {
        "de": "Schiedsrichter",
        "en": "Umpire",
        "cs": "rozhodčí"
      }
    }
  ],
  "period": 2,
  "period_info": {
    "number": 2,
    "total": 5,
    "intermission": false,
    "code": "period_2",
    "period_labels": {
      "de": "2. Satz",
      "en": "Game 2",
      "cs": "2. Set"
    },
    "label_en": "Game 2",
    "labels": {
      "de": "2. Satz",
      "en": "Game 2",
      "cs": "2. Set"
    }
  },
  "stage": {
    "code": "group_stage",
    "name": "Gruppenphase",
    "label_en": "Group stage"
  },
  "round": {
    "code": "group_a",
    "name": "Gruppe A",
    "label_en": "Group A"
  },
  "sport_profile": {
    "sport": "table-tennis",
    "ruleset": "",
    "periods": 5,
    "period_label": "Satz",
    "counters": [],
    "translations": {
      "de": {
        "name": "Tischtennis",
        "period_label": "Satz",
        "break_label": "Satzpause",
        "hint": "Best-of-Five als Ausgangspunkt; andere Formate vor Spielbeginn einstellen.",
        "score_label": "Punkte",
        "sets_label": "Gewonnene Sätze"
      },
      "en": {
        "name": "Table tennis",
        "period_label": "Game",
        "break_label": "Game interval",
        "hint": "Best of five by default; configure other formats before play.",
        "score_label": "Points",
        "sets_label": "Games won"
      },
      "cs": {
        "name": "Stolní tenis",
        "period_label": "Set",
        "break_label": "Přestávka mezi sety",
        "hint": "Výchozí formát na tři vítězné sety; jiný formát nastavte před zápasem.",
        "score_label": "Body v setu",
        "sets_label": "Vyhrané sety"
      }
    },
    "score_mode": "period",
    "score_steps": [
      1
    ],
    "sets_enabled": true,
    "roles": {},
    "show_details": true,
    "show_officials": true,
    "fields": [],
    "result_methods": [],
    "official_roles": [
      {
        "id": "referee",
        "labels": {
          "de": "Schiedsrichter",
          "en": "Umpire",
          "cs": "rozhodčí"
        }
      },
      {
        "id": "assistant_umpire",
        "labels": {
          "de": "Schiedsrichter-Assistent",
          "en": "Assistant umpire",
          "cs": "asistent rozhodčího"
        }
      }
    ],
    "match_term": "match"
  },
  "pairing_confirmed": true,
  "display": {
    "score": true,
    "score_mode": "period",
    "sets": true,
    "counters": [],
    "details": true,
    "officials": true
  },
  "source": {
    "available": true,
    "instance_id": "cc05619b-722f-57f0-8791-dfb5170d7db7",
    "revision": 6,
    "event_id": "table-tennis-demo",
    "selection_token": "a4678969-670e-52a2-a6a4-80ff277b62e2"
  }
}
```

</details>

<details>
<summary>Volleyball in der Satzpause</summary>

```json
{
  "status": "live",
  "revision": 6,
  "event": {
    "name": "13th Cup of Central Europe Cities 2026",
    "date_from": "2026-10-03",
    "date_to": "2026-10-04",
    "location": "U Parku 140/3, Březiněves, Tschechien",
    "logo_path": "",
    "sport": "volleyball",
    "organizer": "",
    "start_time": null,
    "timezone": null,
    "organizer_logo_path": ""
  },
  "match_id": "match-001",
  "order": null,
  "fields": {},
  "result": null,
  "play_area": {
    "id": "field-1",
    "label": "Court 1"
  },
  "left": {
    "id": "vc-praha",
    "name": "VC Praha",
    "short_name": "PRA",
    "country_code": "CZ",
    "club": "",
    "score": 22,
    "counters": {},
    "counter_states": {},
    "sets_won": 1,
    "period_scores": {
      "1": 25,
      "2": 22
    },
    "role": null,
    "fields": {}
  },
  "right": {
    "id": "berlin-volley",
    "name": "Berlin Volley",
    "short_name": "BER",
    "country_code": "DE",
    "club": "",
    "score": 25,
    "counters": {},
    "counter_states": {},
    "sets_won": 1,
    "period_scores": {
      "1": 20,
      "2": 25
    },
    "role": null,
    "fields": {}
  },
  "officials": [
    {
      "country_code": "ES",
      "id": "luis-ramon-perez-macias",
      "name": "Luis Ramon Pérez Macias",
      "position": 1,
      "role": "referee",
      "role_label_en": "Referee",
      "role_labels": {
        "de": "Schiedsrichter",
        "en": "Referee",
        "cs": "Rozhodčí"
      }
    },
    {
      "country_code": "DE",
      "id": "bennet-kruekemeier",
      "name": "Bennet Krükemeier",
      "position": 2,
      "role": "referee",
      "role_label_en": "Referee",
      "role_labels": {
        "de": "Schiedsrichter",
        "en": "Referee",
        "cs": "Rozhodčí"
      }
    },
    {
      "country_code": "ES",
      "id": "juan-carlos-paule",
      "name": "Juan Carlos Paule",
      "position": 3,
      "role": "referee",
      "role_label_en": "Referee",
      "role_labels": {
        "de": "Schiedsrichter",
        "en": "Referee",
        "cs": "Rozhodčí"
      }
    }
  ],
  "period": 2,
  "period_info": {
    "number": 2,
    "total": 5,
    "intermission": true,
    "code": "intermission_after_2",
    "period_labels": {
      "de": "2. Satz",
      "en": "Set 2",
      "cs": "2. Set"
    },
    "label_en": "Interval",
    "labels": {
      "de": "Satzpause",
      "en": "Interval",
      "cs": "Přestávka mezi sety"
    }
  },
  "stage": {
    "code": "group_stage",
    "name": "Gruppenphase",
    "label_en": "Group stage"
  },
  "round": {
    "code": "group_a",
    "name": "Gruppe A",
    "label_en": "Group A"
  },
  "sport_profile": {
    "sport": "volleyball",
    "ruleset": "",
    "periods": 5,
    "period_label": "Satz",
    "counters": [],
    "translations": {
      "de": {
        "name": "Volleyball",
        "period_label": "Satz",
        "break_label": "Satzpause",
        "hint": "",
        "score_label": "Punkte",
        "sets_label": "Gewonnene Sätze"
      },
      "en": {
        "name": "Volleyball",
        "period_label": "Set",
        "break_label": "Interval",
        "hint": "",
        "score_label": "Points",
        "sets_label": "Sets won"
      },
      "cs": {
        "name": "Volejbal",
        "period_label": "Set",
        "break_label": "Přestávka mezi sety",
        "hint": "",
        "score_label": "Body v setu",
        "sets_label": "Vyhrané sety"
      }
    },
    "score_mode": "period",
    "score_steps": [
      1
    ],
    "sets_enabled": true,
    "roles": {},
    "show_details": true,
    "show_officials": true,
    "fields": [],
    "result_methods": [],
    "official_roles": [],
    "match_term": "match"
  },
  "pairing_confirmed": true,
  "display": {
    "score": true,
    "score_mode": "period",
    "sets": true,
    "counters": [],
    "details": true,
    "officials": true
  },
  "source": {
    "available": true,
    "instance_id": "a879d8ba-d6a7-5703-948d-d9bcabb1f633",
    "revision": 6,
    "event_id": "volleyball-demo",
    "selection_token": "7408b6d0-dd9b-5ae5-b1e4-e9d5e21b36d3"
  }
}
```

</details>

<details>
<summary>Keine vorbereitete Paarung</summary>

```json
{
  "status": "scheduled",
  "revision": 6,
  "event": {
    "name": "13th Cup of Central Europe Cities 2026",
    "date_from": "2026-10-03",
    "date_to": "2026-10-04",
    "location": "U Parku 140/3, Březiněves, Tschechien",
    "logo_path": "",
    "sport": "football",
    "organizer": "",
    "start_time": null,
    "timezone": null,
    "organizer_logo_path": ""
  },
  "match_id": "match-001",
  "order": null,
  "fields": {},
  "result": null,
  "play_area": {
    "id": "field-1",
    "label": "Field 1"
  },
  "left": null,
  "right": null,
  "officials": [
    {
      "country_code": "ES",
      "id": "luis-ramon-perez-macias",
      "name": "Luis Ramon Pérez Macias",
      "position": 1,
      "role": "referee",
      "role_label_en": "Referee",
      "role_labels": {
        "de": "Schiedsrichter",
        "en": "Referee",
        "cs": "Rozhodčí"
      }
    },
    {
      "country_code": "DE",
      "id": "bennet-kruekemeier",
      "name": "Bennet Krükemeier",
      "position": 2,
      "role": "referee",
      "role_label_en": "Referee",
      "role_labels": {
        "de": "Schiedsrichter",
        "en": "Referee",
        "cs": "Rozhodčí"
      }
    },
    {
      "country_code": "ES",
      "id": "juan-carlos-paule",
      "name": "Juan Carlos Paule",
      "position": 3,
      "role": "referee",
      "role_label_en": "Referee",
      "role_labels": {
        "de": "Schiedsrichter",
        "en": "Referee",
        "cs": "Rozhodčí"
      }
    }
  ],
  "period": 1,
  "period_info": {
    "number": 1,
    "total": 2,
    "intermission": false,
    "code": "not_started",
    "period_labels": {
      "de": "1. Halbzeit",
      "en": "Half 1",
      "cs": "1. Poločas"
    },
    "label_en": "Half 1",
    "labels": {
      "de": "1. Halbzeit",
      "en": "Half 1",
      "cs": "1. Poločas"
    }
  },
  "stage": {
    "code": "group_stage",
    "name": "Gruppenphase",
    "label_en": "Group stage"
  },
  "round": {
    "code": "group_a",
    "name": "Gruppe A",
    "label_en": "Group A"
  },
  "sport_profile": {
    "sport": "football",
    "ruleset": "",
    "periods": 2,
    "period_label": "Halbzeit",
    "counters": [],
    "translations": {
      "de": {
        "name": "Fußball",
        "period_label": "Halbzeit",
        "break_label": "Halbzeitpause",
        "hint": "",
        "score_label": "Tore",
        "sets_label": "Gewonnene Sätze"
      },
      "en": {
        "name": "Football",
        "period_label": "Half",
        "break_label": "Half-time",
        "hint": "",
        "score_label": "Goals",
        "sets_label": "Sets won"
      },
      "cs": {
        "name": "Fotbal",
        "period_label": "Poločas",
        "break_label": "Poločasová přestávka",
        "hint": "",
        "score_label": "Góly",
        "sets_label": "Vyhrané sety"
      }
    },
    "score_mode": "total",
    "score_steps": [
      1
    ],
    "sets_enabled": false,
    "roles": {},
    "show_details": true,
    "show_officials": true,
    "fields": [],
    "result_methods": [],
    "official_roles": [],
    "match_term": "match"
  },
  "pairing_confirmed": false,
  "display": {
    "score": true,
    "score_mode": "total",
    "sets": false,
    "counters": [],
    "details": true,
    "officials": true
  },
  "source": {
    "available": true,
    "instance_id": "68dacc2e-fd14-5c47-a2fa-f94de70e0893",
    "revision": 6,
    "event_id": "football-demo",
    "selection_token": "16780a85-2451-52de-a922-1b86e65f745f"
  }
}
```

</details>

## Öffentlicher Spielplan

`GET /api/v1/schedule` ist wie `GET /api/v1/live` ohne Anmeldung verfügbar, hat keine
Nebenwirkungen und antwortet mit `Cache-Control: no-store`. Der Endpunkt gilt für alle
Sportarten. Polling im selben Takt wie die Live-Antwort genügt; ein Verbraucher wertet
nur eine neue `source.revision` aus.

```sh
curl --fail http://localhost:8730/api/v1/schedule
```

| Feld | Bedeutung |
|---|---|
| `source` | wie in der Live-Antwort |
| `revision` | Persistente Revision der aktiven Veranstaltung |
| `event` | Wie bei `GET /api/v1/live`, auch vor Freigabe des Spielplans |
| `published` | `false`, solange der Spielplan nicht freigegeben ist; dann ist `matches` leer |
| `timezone` | Zeitzone der Veranstaltung als IANA-Name, etwa `Europe/Berlin`, sonst `null` |
| `sport_profile` | wie in der Live-Antwort, mit den öffentlichen Felddefinitionen |
| `matches` | Spiele, sortiert nach `order` (Spiele ohne Nummer zuletzt), dann Datum, Uhrzeit und ID |

Ohne aktive Veranstaltung: `published: false`, `timezone: null`, `sport_profile: null`,
`matches: []`. Die Freigabe ist ein Schalter je Veranstaltung (`schedule_published`).
Jede Änderung an Spielplan, Teilnehmern, Feldwerten, Ergebnissen und Freigabe erhöht
`source.revision`. Abgesagte Kämpfe werden aus dem Plan entfernt; `order` der übrigen
bleibt unverändert. Einen eigenen Status dafür gibt es nicht.

Jeder Eintrag in `matches`:

| Feld | Bedeutung |
|---|---|
| `id`, `order` | Spiel-ID und Kampf- bzw. Spielnummer (ganze Zahl ab 1 oder `null`) |
| `date`, `time` | geplantes Datum und geplante Uhrzeit (ISO), Ortszeit der Veranstaltung |
| `time_confirmed` | `false`, wenn `time` ein Platzhalter ist. In diesem Fall die Uhrzeit nicht als Kampfzeit anzeigen. Ohne Platzhaltermarkierung fehlt das Feld. |
| `play_area` | `{id, label}` wie in der Live-Antwort |
| `stage`, `round` | wie in der Live-Antwort |
| `status` | `scheduled`, `ready`, `live` oder `finished`; gespeichertes `paused` erscheint als `live` |
| `current` | `true` für das aktuell ausgewählte Spiel |
| `participant_1`, `participant_2` | geplante Teilnehmer in Paarungsreihenfolge, nicht nach Bildschirmseite; `null`, solange offen |
| `placeholder_1`, `placeholder_2` | Platzhaltertext für offene Teilnehmer, etwa „Sieger Kampf 3“; sonst `""` |
| `fields` | öffentliche Werte der Spielfelder (`target: match`) |
| `officials` | wie in der Live-Antwort |
| `result` | bestätigtes Ergebnis bei `finished`, sonst `null` |

Ein Teilnehmerobjekt enthält `id`, `name`, `short_name`, `country_code`, `club`,
`role`, `score`, `sets_won` und `fields`. `role`, `score`, `sets_won` und `fields`
folgen den Regeln der Live-Antwort; die Rolle ergibt sich aus der Paarungsposition.
Vor der bestätigten Paarung sind `score` und `sets_won` `null`.

### Ergebnis

`result` steht in der Live-Antwort und im Spielplan, nur bei `finished`:

| Feld | Bedeutung |
|---|---|
| `winner_id` | ID des bestätigten Siegers, sonst `null` (etwa bei Unentschieden) |
| `method` | `{id, labels}` aus `sport_profile.result_methods`, sonst `null` |
| `end_period` | Abschnitt, in dem der Wettkampf endete, sonst `null` |
| `end_time` | bei vorzeitigem Ende: Sekunden seit Beginn von `end_period`; sonst fehlt das Feld |
| `votes` | Stimmen der Punktrichter je Teilnehmer-ID, etwa `{"a": 4, "b": 1}`; sonst fehlt das Feld |

LiveScore ermittelt keinen Sieger, misst keine Zeit und zählt keine Stimmen. Das
Ergebnis ist, was der Bediener beim Spielende oder danach bestätigt (siehe
[Bedien-API](#bedien-api)). Wiederöffnen verwirft das Ergebnis; es wird beim
erneuten Beenden wieder bestätigt.

### Profilfelder, Siegarten und Funktionen

Sportartspezifische Angaben wie Gewichtsklasse oder Wiegegewicht sind Felder, die das
Sportprofil festlegt. Das allgemeine Datenmodell kennt keine Boxbegriffe. Felder
beschreiben Werte; sie steuern keine Uhr, keinen Abschnittswechsel und keine Regel.

| Feld | Bedeutung |
|---|---|
| `id` | stabile ID, eindeutig über alle Ziele; gleichzeitig der Schlüssel in `fields` |
| `target` | `participant`, `match` oder `match_participant` |
| `type` | `text`, `number`, `date`, `age` oder `choice` |
| `unit` | optionale Einheit, etwa `kg`, `cm` oder `s`; die Zahl bleibt ohne Einheit |
| `public` | ob der Wert in öffentlichen Antworten erscheint; Standard `false` |
| `source` | nur bei `age`: ID des Datumsfelds desselben Ziels, aus dem das Alter berechnet wird |
| `options` | nur bei `choice`: Liste aus `{id, labels}` mit DE/EN/CS |
| `translations` | `de`, `en`, `cs` mit `label` |

Öffentliche Antworten enthalten nur Definitionen mit `public: true`. Ein Feld vom
Typ `age` liefert das Alter in vollen Jahren am ersten Veranstaltungstag; das
Datumsfeld selbst kann privat bleiben. Ein Feld vom Typ `choice` liefert die ID der
gewählten Option; die Bezeichnung steht in der Definition. Freitext erscheint
unübersetzt in jeder Ausgabesprache, deshalb sind wiederkehrende Begriffe Optionen.
`date`-Werte sind ISO-Daten (`2004-03-02`), `number`-Werte JSON-Zahlen.

`result_methods` und `official_roles` sind Listen aus `{id, labels}` mit DE/EN/CS.
Gespeicherte Werte müssen zur Definition passen. Eine Definition, Option, Siegart
oder Funktion, für die Werte gespeichert sind, lässt sich nicht entfernen.

### Box-Standardprofil

Das mitgelieferte Profil `standard-boxing` enthält diese Felder, Siegarten und
Funktionen. Eine Veranstaltung erhält wie bisher eine Kopie; Texte und Sichtbarkeit
sind dort änderbar. Bestehende Installationen behalten ihr Bibliotheksprofil; siehe
[Upgrade](#upgrade-und-api-umstellung).
Bezeichnungen mit Beleg folgen den DBV-Wettkampfbestimmungen (WKB, Stand 01.11.2026),
den World Boxing Competition Rules (WB, Februar 2024) und dem ČBA Soutěžní řád 2025.
Belegt sind bei den Feldern im Englischen Weight category, Weight limit, Number of
rounds, Round duration, Rest period, Age category und Official weight (WB), im
Tschechischen Váhová kategorie, Váhový limit, Počet kol, Délka kola, Pauza mezi koly
und Věková kategorie (ČBA). Die übrigen Bezeichnungen sind Vorschläge, darunter die
Optionen der Auslage und der Art der Grenze; WB führt dafür „Under (Max limit)“ und
„Over (Min limit)“.

| ID | Ziel | Typ | Einheit | öffentlich | Bezeichnung (de) |
|---|---|---|---|---|---|
| `first_name`, `last_name` | participant | text | | ja | Vorname, Nachname |
| `nation_code` | participant | text | | ja | Nationenkürzel, etwa `GER` (optional; die Grafik übersetzt `country_code` nicht) |
| `birth_date` | participant | date | | nein | Geburtsdatum |
| `birth_year` | participant | number | | nein | Geburtsjahr |
| `age` | participant | age (aus `birth_date`) | | nein, je Veranstaltung im Profil freizugeben | Alter |
| `height` | participant | number | cm | ja | Größe |
| `reach` | participant | number | cm | ja | Reichweite |
| `record` | participant | text | | ja | Bilanz (Siege-Niederlagen-Unentschieden, etwa `12-3-1`) |
| `total_bouts`, `wins`, `losses`, `draws` | participant | number | | ja | Bisherige Kämpfe, Siege, Niederlagen, Unentschieden |
| `stance` | participant | choice: `orthodox`, `southpaw` | | ja | Auslage: Rechtsauslage, Linksauslage |
| `weight_category` | match | text | | ja | Gewichtsklasse (WB: weight category), nur die Bezeichnung, etwa „Elite Männer“ |
| `weight_limit` | match | number | kg | ja | Gewichtsgrenze |
| `weight_limit_type` | match | choice: `max`, `min` | | ja | Art der Grenze: bis bzw. über (für die offene schwerste Klasse) |
| `age_class` | match | text | | ja | Altersklasse |
| `gender_category` | match | text | | ja | Geschlechtsklasse laut Meldung |
| `rounds` | match | number | | ja | Rundenzahl |
| `round_duration` | match | number | s | ja | Rundendauer |
| `rest_duration` | match | number | s | ja | Dauer der Rundenpause |
| `weigh_in` | match_participant | number | kg | ja | Wiegegewicht |
| `planned_weight` | match_participant | number | kg | ja | Gemeldetes Gewicht |
| `time_status` | match | text | | nein | `event_start_placeholder` markiert eine Platzhalterzeit und ergibt im öffentlichen Spielplan `time_confirmed: false`. |

Die vier Kampfzahlen vor dem Kampf sind optionale, nichtnegative ganze Zahlen.
`0` ist ein erfasster Wert. Bei `"fields": {"total_bouts": 15}` ist ausschließlich
die Gesamtzahl bekannt. Siege, Niederlagen und Unentschieden bleiben unbekannt
und werden in der Grafik ausgelassen oder als Strich angezeigt. LiveScore veröffentlicht `record`
bei strukturierten Angaben nur aus einer vollständigen, öffentlichen und stimmigen
Bilanz, sofern das öffentliche Textfeld dafür definiert ist. Ohne strukturierte
Angaben bleibt ein vorhandener `record` unverändert lesbar. Stimmen Gesamtzahl
und Summe nicht überein, erscheinen die gelieferten Zahlen weiterhin einzeln und
die Bedienung weist auf die Abweichung hin.

`planned_weight` und `weigh_in` sind eigenständige Werte derselben Person im
jeweiligen Kampf. Im öffentlichen Profil und in den Feldwerten bleiben
`birth_date`, `birth_year` und `time_status` privat.

`rounds` und die Dauern beschreiben den geplanten Kampf. Sie steuern keine Uhr und
keinen Abschnittswechsel. Die Abschnittsnavigation bleibt bei `sport_profile.periods`.

Siegarten (`result_methods`; de nach WKB, en nach WB; für cs belegt die ČBA-Ordnung,
čl. 16, nur die Kürzel des Kampfprotokolls, die Langtexte sind offen):

| ID | de | en | cs (Kürzel) |
|---|---|---|---|
| `points` | Sieg nach Punkten (WP) | Win on points | WP |
| `rsc` | Sieg durch Abbruch (RSC) | Referee stops contest | RSC |
| `rsc_i` | Sieg durch Verletzung (RSC-I) | Referee Stops Contest – Injury (RSC-I) | RSC-I |
| `ko` | Sieg durch Niederschlag (KO) | Knockout | KO |
| `abandon` | Sieg durch Aufgabe (ABD) | Abandonment | ABD |
| `disqualification` | Sieg durch Disqualifikation (DSQ) | Disqualification | DSQ |
| `walkover` | Sieg durch Walkover (WO) | Walkover | WO |
| `draw` | Unentschieden (DRAW) | Draw | N (remíza) |

„Einstimmig“ und „geteilt“ sind keine eigenen Siegarten; das Stimmenverhältnis
steht in `result.votes` (WKB § 74).

Funktionen der Officials (`official_roles`; de nach WKB §§ 97 und 99, en nach WB 6.1.1,
cs nach ČBA čl. 15): `referee` – Ringrichter / Referee / ringový rozhodčí; `judge` –
Punktrichter / Judge / bodový rozhodčí.

### Datenschutz

Private Werte wie das Geburtsdatum erscheinen nie in `GET /api/v1/live` oder
`GET /api/v1/schedule`. Sie stehen nur in den geschützten Bedien-Endpunkten, im
WebSocket und in Exporten. Bei `auth.enabled: false` sind auch diese ohne Anmeldung
erreichbar; private Werte sind dann im lokalen Netz lesbar.

### Beispiel: Spielplan

Synthetische Daten aus `examples/boxen-beispiel-2026.json`: Kampf 1 ausgewählt,
vorbereitet, gestartet und mit Ergebnis beendet, danach Kampf 2 ausgewählt. Das
Beispiel wird gegen die Implementierung geprüft; die UUIDs unter `source` sind
Beispielwerte.

<details>
<summary>Spielplan einer Boxveranstaltung</summary>

```json
{
  "source": {
    "available": true,
    "instance_id": "3f0c2a1e-8b4d-4e6f-9a7b-1c2d3e4f5a6b",
    "revision": 6,
    "event_id": "box",
    "selection_token": "9d8c7b6a-5f4e-4d3c-8b2a-1f0e9d8c7b6a"
  },
  "revision": 5,
  "event": {
    "name": "Box-Beispielveranstaltung 2026",
    "date_from": "2026-12-19",
    "date_to": "2026-12-19",
    "location": "Musterhalle, Musterstadt",
    "logo_path": "",
    "sport": "boxing",
    "organizer": "",
    "start_time": null,
    "timezone": "Europe/Berlin",
    "organizer_logo_path": ""
  },
  "published": true,
  "timezone": "Europe/Berlin",
  "sport_profile": {
    "sport": "boxing",
    "ruleset": "",
    "periods": 3,
    "period_label": "Runde",
    "counters": [],
    "translations": {
      "de": {
        "name": "Boxen",
        "period_label": "Runde",
        "break_label": "Rundenpause",
        "hint": "",
        "score_label": "",
        "sets_label": "Gewonnene Sätze"
      },
      "en": {
        "name": "Boxing",
        "period_label": "Round",
        "break_label": "Rest period",
        "hint": "",
        "score_label": "",
        "sets_label": "Sets won"
      },
      "cs": {
        "name": "Box",
        "period_label": "Kolo",
        "break_label": "Minutová pauza mezi koly",
        "hint": "",
        "score_label": "",
        "sets_label": "Vyhrané sety"
      }
    },
    "score_mode": "none",
    "score_steps": [
      1
    ],
    "sets_enabled": false,
    "roles": {
      "participant_1": {
        "id": "red",
        "labels": {
          "de": "Rote Ecke",
          "en": "Red corner",
          "cs": "Červený roh"
        }
      },
      "participant_2": {
        "id": "blue",
        "labels": {
          "de": "Blaue Ecke",
          "en": "Blue corner",
          "cs": "Modrý roh"
        }
      }
    },
    "show_details": false,
    "show_officials": true,
    "fields": [
      {
        "id": "first_name",
        "target": "participant",
        "type": "text",
        "unit": "",
        "public": true,
        "source": null,
        "options": [],
        "translations": {
          "de": {
            "label": "Vorname"
          },
          "en": {
            "label": "First name"
          },
          "cs": {
            "label": "Jméno"
          }
        }
      },
      {
        "id": "last_name",
        "target": "participant",
        "type": "text",
        "unit": "",
        "public": true,
        "source": null,
        "options": [],
        "translations": {
          "de": {
            "label": "Nachname"
          },
          "en": {
            "label": "Last name"
          },
          "cs": {
            "label": "Příjmení"
          }
        }
      },
      {
        "id": "nation_code",
        "target": "participant",
        "type": "text",
        "unit": "",
        "public": true,
        "source": null,
        "options": [],
        "translations": {
          "de": {
            "label": "Nationenkürzel"
          },
          "en": {
            "label": "Nation code"
          },
          "cs": {
            "label": "Kód země"
          }
        }
      },
      {
        "id": "height",
        "target": "participant",
        "type": "number",
        "unit": "cm",
        "public": true,
        "source": null,
        "options": [],
        "translations": {
          "de": {
            "label": "Größe"
          },
          "en": {
            "label": "Height"
          },
          "cs": {
            "label": "Výška"
          }
        }
      },
      {
        "id": "reach",
        "target": "participant",
        "type": "number",
        "unit": "cm",
        "public": true,
        "source": null,
        "options": [],
        "translations": {
          "de": {
            "label": "Reichweite"
          },
          "en": {
            "label": "Reach"
          },
          "cs": {
            "label": "Dosah"
          }
        }
      },
      {
        "id": "record",
        "target": "participant",
        "type": "text",
        "unit": "",
        "public": true,
        "source": null,
        "options": [],
        "translations": {
          "de": {
            "label": "Bilanz"
          },
          "en": {
            "label": "Record"
          },
          "cs": {
            "label": "Bilance"
          }
        }
      },
      {
        "id": "stance",
        "target": "participant",
        "type": "choice",
        "unit": "",
        "public": true,
        "source": null,
        "options": [
          {
            "id": "orthodox",
            "labels": {
              "de": "Rechtsauslage",
              "en": "Orthodox",
              "cs": "Pravák"
            }
          },
          {
            "id": "southpaw",
            "labels": {
              "de": "Linksauslage",
              "en": "Southpaw",
              "cs": "Levák"
            }
          }
        ],
        "translations": {
          "de": {
            "label": "Auslage"
          },
          "en": {
            "label": "Stance"
          },
          "cs": {
            "label": "Postoj"
          }
        }
      },
      {
        "id": "weight_category",
        "target": "match",
        "type": "text",
        "unit": "",
        "public": true,
        "source": null,
        "options": [],
        "translations": {
          "de": {
            "label": "Gewichtsklasse"
          },
          "en": {
            "label": "Weight category"
          },
          "cs": {
            "label": "Váhová kategorie"
          }
        }
      },
      {
        "id": "weight_limit",
        "target": "match",
        "type": "number",
        "unit": "kg",
        "public": true,
        "source": null,
        "options": [],
        "translations": {
          "de": {
            "label": "Gewichtsgrenze"
          },
          "en": {
            "label": "Weight limit"
          },
          "cs": {
            "label": "Váhový limit"
          }
        }
      },
      {
        "id": "weight_limit_type",
        "target": "match",
        "type": "choice",
        "unit": "",
        "public": true,
        "source": null,
        "options": [
          {
            "id": "max",
            "labels": {
              "de": "bis",
              "en": "up to",
              "cs": "do"
            }
          },
          {
            "id": "min",
            "labels": {
              "de": "über",
              "en": "over",
              "cs": "nad"
            }
          }
        ],
        "translations": {
          "de": {
            "label": "Art der Grenze"
          },
          "en": {
            "label": "Limit type"
          },
          "cs": {
            "label": "Typ limitu"
          }
        }
      },
      {
        "id": "age_class",
        "target": "match",
        "type": "text",
        "unit": "",
        "public": true,
        "source": null,
        "options": [],
        "translations": {
          "de": {
            "label": "Altersklasse"
          },
          "en": {
            "label": "Age category"
          },
          "cs": {
            "label": "Věková kategorie"
          }
        }
      },
      {
        "id": "rounds",
        "target": "match",
        "type": "number",
        "unit": "",
        "public": true,
        "source": null,
        "options": [],
        "translations": {
          "de": {
            "label": "Rundenzahl"
          },
          "en": {
            "label": "Number of rounds"
          },
          "cs": {
            "label": "Počet kol"
          }
        }
      },
      {
        "id": "round_duration",
        "target": "match",
        "type": "number",
        "unit": "s",
        "public": true,
        "source": null,
        "options": [],
        "translations": {
          "de": {
            "label": "Rundendauer"
          },
          "en": {
            "label": "Round duration"
          },
          "cs": {
            "label": "Délka kola"
          }
        }
      },
      {
        "id": "rest_duration",
        "target": "match",
        "type": "number",
        "unit": "s",
        "public": true,
        "source": null,
        "options": [],
        "translations": {
          "de": {
            "label": "Dauer der Rundenpause"
          },
          "en": {
            "label": "Rest period"
          },
          "cs": {
            "label": "Pauza mezi koly"
          }
        }
      },
      {
        "id": "weigh_in",
        "target": "match_participant",
        "type": "number",
        "unit": "kg",
        "public": true,
        "source": null,
        "options": [],
        "translations": {
          "de": {
            "label": "Wiegegewicht"
          },
          "en": {
            "label": "Official weight"
          },
          "cs": {
            "label": "Hmotnost při vážení"
          }
        }
      },
      {
        "id": "total_bouts",
        "target": "participant",
        "type": "number",
        "unit": "",
        "public": true,
        "source": null,
        "options": [],
        "translations": {
          "de": {
            "label": "Bisherige Kämpfe"
          },
          "en": {
            "label": "Previous bouts"
          },
          "cs": {
            "label": "Předchozí zápasy"
          }
        }
      },
      {
        "id": "wins",
        "target": "participant",
        "type": "number",
        "unit": "",
        "public": true,
        "source": null,
        "options": [],
        "translations": {
          "de": {
            "label": "Siege"
          },
          "en": {
            "label": "Wins"
          },
          "cs": {
            "label": "Výhry"
          }
        }
      },
      {
        "id": "losses",
        "target": "participant",
        "type": "number",
        "unit": "",
        "public": true,
        "source": null,
        "options": [],
        "translations": {
          "de": {
            "label": "Niederlagen"
          },
          "en": {
            "label": "Losses"
          },
          "cs": {
            "label": "Prohry"
          }
        }
      },
      {
        "id": "draws",
        "target": "participant",
        "type": "number",
        "unit": "",
        "public": true,
        "source": null,
        "options": [],
        "translations": {
          "de": {
            "label": "Unentschieden"
          },
          "en": {
            "label": "Draws"
          },
          "cs": {
            "label": "Remízy"
          }
        }
      },
      {
        "id": "gender_category",
        "target": "match",
        "type": "text",
        "unit": "",
        "public": true,
        "source": null,
        "options": [],
        "translations": {
          "de": {
            "label": "Geschlechtsklasse"
          },
          "en": {
            "label": "Gender category"
          },
          "cs": {
            "label": "Kategorie podle pohlaví"
          }
        }
      },
      {
        "id": "planned_weight",
        "target": "match_participant",
        "type": "number",
        "unit": "kg",
        "public": true,
        "source": null,
        "options": [],
        "translations": {
          "de": {
            "label": "Gemeldetes Gewicht"
          },
          "en": {
            "label": "Declared weight"
          },
          "cs": {
            "label": "Nahlášená hmotnost"
          }
        }
      }
    ],
    "result_methods": [
      {
        "id": "points",
        "labels": {
          "de": "Sieg nach Punkten (WP)",
          "en": "Win on points",
          "cs": "WP"
        }
      },
      {
        "id": "rsc",
        "labels": {
          "de": "Sieg durch Abbruch (RSC)",
          "en": "Referee stops contest",
          "cs": "RSC"
        }
      },
      {
        "id": "rsc_i",
        "labels": {
          "de": "Sieg durch Verletzung (RSC-I)",
          "en": "Referee Stops Contest – Injury (RSC-I)",
          "cs": "RSC-I"
        }
      },
      {
        "id": "ko",
        "labels": {
          "de": "Sieg durch Niederschlag (KO)",
          "en": "Knockout",
          "cs": "KO"
        }
      },
      {
        "id": "abandon",
        "labels": {
          "de": "Sieg durch Aufgabe (ABD)",
          "en": "Abandonment",
          "cs": "ABD"
        }
      },
      {
        "id": "disqualification",
        "labels": {
          "de": "Sieg durch Disqualifikation (DSQ)",
          "en": "Disqualification",
          "cs": "DSQ"
        }
      },
      {
        "id": "walkover",
        "labels": {
          "de": "Sieg durch Walkover (WO)",
          "en": "Walkover",
          "cs": "WO"
        }
      },
      {
        "id": "draw",
        "labels": {
          "de": "Unentschieden (DRAW)",
          "en": "Draw",
          "cs": "N (remíza)"
        }
      }
    ],
    "official_roles": [
      {
        "id": "referee",
        "labels": {
          "de": "Ringrichter",
          "en": "Referee",
          "cs": "ringový rozhodčí"
        }
      },
      {
        "id": "judge",
        "labels": {
          "de": "Punktrichter",
          "en": "Judge",
          "cs": "bodový rozhodčí"
        }
      }
    ],
    "match_term": "bout"
  },
  "matches": [
    {
      "id": "bout-01",
      "order": 1,
      "date": "2026-12-19",
      "time": "18:15:00",
      "play_area": {
        "id": "ring",
        "label": "Ring"
      },
      "stage": null,
      "round": null,
      "status": "finished",
      "current": false,
      "participant_1": {
        "id": "alex-muster",
        "name": "Alex Muster",
        "short_name": "MUSTER",
        "country_code": "DE",
        "club": "BC Musterstadt",
        "role": {
          "id": "red",
          "labels": {
            "de": "Rote Ecke",
            "en": "Red corner",
            "cs": "Červený roh"
          }
        },
        "score": null,
        "sets_won": null,
        "fields": {
          "first_name": "Alex",
          "last_name": "Muster",
          "nation_code": "GER",
          "height": 178,
          "stance": "orthodox",
          "weigh_in": 74.2
        }
      },
      "participant_2": {
        "id": "ben-beispiel",
        "name": "Ben Beispiel",
        "short_name": "BEISPIEL",
        "country_code": "CZ",
        "club": "SK Beispielov",
        "role": {
          "id": "blue",
          "labels": {
            "de": "Blaue Ecke",
            "en": "Blue corner",
            "cs": "Modrý roh"
          }
        },
        "score": null,
        "sets_won": null,
        "fields": {
          "first_name": "Ben",
          "last_name": "Beispiel",
          "weigh_in": 74.8
        }
      },
      "placeholder_1": "",
      "placeholder_2": "",
      "fields": {
        "weight_category": "Elite Männer",
        "weight_limit": 75,
        "weight_limit_type": "max",
        "rounds": 3,
        "round_duration": 180,
        "rest_duration": 60
      },
      "officials": [
        {
          "country_code": "DE",
          "id": "ref-1",
          "name": "Chris Probe",
          "position": 1,
          "role": "referee",
          "role_label_en": "Referee",
          "role_labels": {
            "de": "Ringrichter",
            "en": "Referee",
            "cs": "ringový rozhodčí"
          }
        },
        {
          "country_code": "CZ",
          "id": "judge-1",
          "name": "Fritzi Vorlage",
          "position": 2,
          "role": "judge",
          "role_label_en": "Judge",
          "role_labels": {
            "de": "Punktrichter",
            "en": "Judge",
            "cs": "bodový rozhodčí"
          }
        }
      ],
      "result": {
        "winner_id": "alex-muster",
        "method": {
          "id": "points",
          "labels": {
            "de": "Sieg nach Punkten (WP)",
            "en": "Win on points",
            "cs": "WP"
          }
        },
        "end_period": 3,
        "votes": {
          "alex-muster": 4,
          "ben-beispiel": 1
        }
      }
    },
    {
      "id": "bout-02",
      "order": 2,
      "date": "2026-12-19",
      "time": "18:45:00",
      "play_area": {
        "id": "ring",
        "label": "Ring"
      },
      "stage": null,
      "round": null,
      "status": "scheduled",
      "current": true,
      "participant_1": null,
      "participant_2": {
        "id": "dana-test",
        "name": "Dana Test",
        "short_name": "TEST",
        "country_code": "DE",
        "club": "",
        "role": {
          "id": "blue",
          "labels": {
            "de": "Blaue Ecke",
            "en": "Blue corner",
            "cs": "Modrý roh"
          }
        },
        "score": null,
        "sets_won": null,
        "fields": {
          "first_name": "Dana",
          "last_name": "Test"
        }
      },
      "placeholder_1": "Noch offen",
      "placeholder_2": "",
      "fields": {
        "weight_category": "Jugend männlich",
        "weight_limit": 60,
        "weight_limit_type": "max",
        "rounds": 3,
        "round_duration": 120,
        "rest_duration": 60
      },
      "officials": [],
      "result": null
    },
    {
      "id": "bout-03",
      "order": 3,
      "date": "2026-12-19",
      "time": "19:15:00",
      "play_area": {
        "id": "ring",
        "label": "Ring"
      },
      "stage": null,
      "round": null,
      "status": "scheduled",
      "current": false,
      "participant_1": {
        "id": "eli-entwurf",
        "name": "Eli Entwurf",
        "short_name": "ENTWURF",
        "country_code": "DE",
        "club": "BC Musterstadt",
        "role": {
          "id": "red",
          "labels": {
            "de": "Rote Ecke",
            "en": "Red corner",
            "cs": "Červený roh"
          }
        },
        "score": null,
        "sets_won": null,
        "fields": {
          "first_name": "Eli",
          "last_name": "Entwurf",
          "stance": "southpaw"
        }
      },
      "participant_2": null,
      "placeholder_1": "",
      "placeholder_2": "Sieger Kampf 2",
      "fields": {
        "weight_category": "Elite Männer",
        "weight_limit": 92,
        "weight_limit_type": "min",
        "rounds": 3
      },
      "officials": [],
      "result": null
    }
  ]
}
```

</details>

## Softwarestand

`GET /api/version` ist öffentlich und liefert den Stand des laufenden Programms, so wie
er beim Start aus der Buildinformation der Installation (`installation.json`) gelesen
wurde:

```json
{"version": "0.4.2", "commit": "0123456789abcdef0123456789abcdef01234567", "branch": "main", "dirty": false}
```

`commit` ist der vollständige Git-Commit. `branch` ist `null`, wenn die Installation
aus einem Stand ohne Branch kam, etwa aus einem Tag. `dirty` ist `true`, wenn die Quelle
lokale Änderungen hatte. Ohne Installation, etwa beim Start aus einem Checkout, sind
`commit` und `branch` `null`; sie werden nie aus Git abgeleitet. Bis 0.3.0 enthielt die
Antwort nur `version`. `livescore --status` vergleicht diesen Stand mit dem installierten,
und die Oberfläche zeigt die Version im Kopfband hinter dem Anwendungsnamen, Commit
und Branch im Tooltip; Seiten ohne Kopfband zeigen sie in der Fußzeile.

## Upgrade und API-Umstellung

Version 0.4.2 ergänzt `sport_profile` in `GET /api/v1/live` und `GET /api/v1/schedule`
um `match_term` (`match` oder `bout`, siehe [Funktionen und Beschriftungen](#funktionen-und-beschriftungen)).
Das Feld legt nur die Wortwahl der LiveScore-Seiten fest. Keine Route ändert sich, kein
bestehendes Feld ändert Namen oder Bedeutung. Ein Upgrade setzt im Boxprofil der
Bibliothek einmal `bout`; vorhandene Veranstaltungen liefern `match`, bis der Bediener
das Bibliotheksprofil übernimmt. Das Tischtennis-Standardprofil führt die Funktionen
`referee` (Umpire) und `assistant_umpire`. Neue Tischtennisveranstaltungen liefern bei
Officials ohne Funktion daher `role_label_en` „Umpire“. Dateien mit `match_term` liest 0.4.1
nicht ([Dateien und Migration](DATA_MODEL.md#dateien-und-migration)).

Version 0.4.1 ändert keine Route, kein Feld und nicht das Persistenzformat. Neu
bereitgestellte Standardprofile tragen in `sport_profile.translations` die Bezeichnungen
nach den Regelwerken, etwa beim Boxen `break_label` „Rest period“ statt „Round break“
(siehe [Sportprofile](SPORT_PROFILES.md)). Vorhandene Bibliotheksprofile und
Veranstaltungskopien behalten ihre Texte. Ausnahme sind Zähler des Blindenfußballs ohne
eigene Übersetzung, etwa in älteren Profilen: Sie zeigen auf Englisch und Tschechisch die
neuen Bezeichnungen, zum Beispiel en „Accumulated fouls“ und cs „Druhý pokutový kop“.
Vorschau und Übernahme einer Arbeitsmappe
blockieren die übrigen Anfragen nicht mehr.

Version 0.4.0 ergänzt `GET /api/v1/live` und `GET /api/v1/schedule` nur um neue Felder:
`event` mit den [Veranstaltungsangaben](#veranstaltungsangaben), im Spielplan
`time_confirmed: false` bei Platzhalterzeiten und bei Teilnehmern `record` aus der
Kampfstatistik, wenn das Profil es vorsieht. Kein bestehendes Feld ändert Namen oder
Bedeutung; `event.sport` ist ein Anzeigetext. Neu sind die Bedienendpunkte
`POST /api/v1/live/start-planned` und `POST /api/v1/config/matches/remove` sowie die
[XLSX-Arbeitsmappe](#xlsx-arbeitsmappe) unter `/api/v1/xlsx`. Bediener dürfen
Veranstaltungen anlegen, als neue importieren und Bibliotheksprofile unverändert
übernehmen, siehe [Sportprofile wählen und verwalten](#sportprofile-wählen-und-verwalten).
Das Upgrade installiert die Abhängigkeit `openpyxl`; die JSON-Schema-Version bleibt 1.

Version 0.3.1 ergänzt `GET /api/version` um `commit`, `branch` und `dirty`, siehe
[Softwarestand](#softwarestand).

Version 0.3.0 ergänzt den öffentlichen Spielplan `GET /api/v1/schedule`, Profilfelder,
bestätigte Ergebnisse und Funktionen der Officials. `GET /api/v1/live` erhält nur neue
Felder: `order`, `fields`, `result`, je Seite `club` und `fields`, bei Officials
`role_labels` und im Profil `fields`, `result_methods` und `official_roles`. Kein
bestehendes Feld ändert Namen oder Bedeutung; ohne neue Profildefinitionen lautet die
Funktion der Officials weiterhin `referee`. Bestehende Dateien bleiben ohne Umschreiben
ladbar, die JSON-Schema-Version bleibt 1. Dateien mit Profilfeldern, Ergebnissen oder
Funktionen benötigen 0.3.0 oder neuer.

Ebenfalls neu in 0.3.0 sind die [CSV-Listen](#csv-listen-für-teilnehmer-und-spielplan)
unter `/api/v1/csv/…` für Operatoren und Admins. Konfigurationsänderungen während eines
vorbereiteten oder laufenden Spiels sind nicht mehr ganz gesperrt: Gesperrt bleiben
Veranstaltung, Play Areas sowie Teilnehmer und Referees dieses Spiels.

Das Upgrade ändert vorhandene Bibliotheksprofile nicht. Eine Installation, die
`standard-boxing` bereits kennt, erhält die neuen Boxfelder deshalb nicht automatisch.
Das vollständige Profil enthält `examples/boxen-beispiel-2026.json`: Diese Datei als
Veranstaltung importieren und ihr Profil unter „Sportprofile“ für die eigene
Veranstaltung übernehmen oder in der Bibliothek speichern.

Version 0.2.2 liefert die hier beschriebene Live-Ausgabe am bestehenden Endpunkt;
es gibt keine parallele alte API. Die allgemeinen `pause`-/`resume`-Endpunkte
sind entfallen; Abschnittspausen werden ausschließlich über `intermission` erfasst. Angeschlossene Anwendungen müssen insbesondere
`display`, nullable Punkt-/Satzwerte, Abschnittshistorien, Rollen und den neuen
Quellenkontext berücksichtigen. Ein deaktivierter Score wird nicht als 0:0 geliefert.
Englische Abschnittstexte verwenden die Form „Round 2“.

`sudo livescore --upgrade` erhält Veranstaltungen, eingebettete Profilkopien,
Administratorvorlagen und Passwörter. Fehlende Profil- und Match-Felder alter Dateien
werden beim Laden sinnvoll ergänzt. Die JSON-Schema-Version bleibt 1; die Prag-Dateien
bleiben importierbar. Neue Standardprofile werden nur der Bibliothek hinzugefügt.
Archive mit Abschnittspunkten oder Satzständen benötigen diese oder eine neuere
LiveScore-Version. Ältere Programme mit strikter Feldvalidierung können sie ablehnen.

## Bedien-API

Bei aktiviertem Auth sind diese Endpunkte und der WebSocket geschützt.
`matches` und `tournament` enthalten rohe Verwaltungsdaten; für externe Grafiken
die aufbereitete öffentliche Live-Antwort einschließlich `display` verwenden.
Interaktive OpenAPI-Dokumentation liegt unter `/docs`, das Schema unter
`/openapi.json`; beides ist dann nur für Admins zugänglich.

| Methode / Pfad | Bedeutung |
|---|---|
| `GET /api/v1/tournament` | vollständiger UI-Snapshot, ohne Ereignisliste, mit `live` und `can_undo` |
| `GET /api/v1/matches` | Spielplan inklusive Spielstatus und teilnehmerbezogenen Scores |
| `GET /api/v1/events` | Ereignisse ohne interne Request-Signatur |
| `POST /api/v1/config/event` | Veranstaltung setzen, einschließlich `schedule_published` und `timezone` |
| `POST /api/v1/config/play-areas` | Play Area anlegen/über ID aktualisieren |
| `POST /api/v1/config/participants` | Teilnehmer anlegen/über ID aktualisieren, einschließlich `club` und `fields` |
| `POST /api/v1/config/referees` | Referee mit `id`, `name`, optional `country_code` anlegen/aktualisieren |
| `POST /api/v1/config/matches` | geplantes Spiel anlegen/über ID aktualisieren, einschließlich `order`, `fields`, `participant_fields` und `official_roles` |
| `POST /api/v1/live/select` | geplantes oder beendetes Spiel auswählen |
| `POST /api/v1/live/prepare` | Paarung bestätigen/korrigieren und L/R festlegen |
| `POST /api/v1/live/unprepare` | Vorbereitung zurücknehmen |
| `POST /api/v1/live/start` | vorbereitetes Spiel starten |
| `POST /api/v1/live/start-planned` | geplantes Spiel mit vorhandener Paarung in einer Aktion auswählen, vorbereiten und starten |
| `POST /api/v1/config/matches/remove` | geplantes Spiel aus dem Plan entfernen |
| `POST /api/v1/live/score` | konfigurierter positiver oder negativer Punkteschritt für die aktuelle Seite |
| `POST /api/v1/live/sets` | manuell +1 oder −1 gewonnener Satz für die aktuelle Seite |
| `POST /api/v1/live/counter` | +1 oder −1 für einen Teilnehmer-Counter im aktuellen Abschnitt |
| `POST /api/v1/live/period` | bestätigter Wechsel zum nächsten Abschnitt, nur live/paused |
| `POST /api/v1/live/intermission` | Pause zwischen Abschnitten setzen/zurücknehmen (`intermission`: true/false), nur live/paused |
| `POST /api/v1/live/switch-sides` | nur L/R tauschen (ready/live/paused) |
| `POST /api/v1/live/undo` | letzte geeignete Punkte- oder Satzaktion zurücknehmen |
| `POST /api/v1/live/finish` | Spiel beenden (live/paused → finished), optional mit bestätigtem `result` |
| `POST /api/v1/live/result` | Ergebnis des ausgewählten beendeten Spiels bestätigen oder korrigieren; `result: null` entfernt es |
| `POST /api/v1/live/reopen` | ausgewähltes beendetes Spiel wieder öffnen (finished → live) |
| `POST /api/v1/live/reset` | ausgewähltes Spiel zurücksetzen (ready/live/paused/finished → scheduled), Operator und Admin |
| `WS /api/v1/ws` | initialer UI-Snapshot, weitere Snapshots, Heartbeat alle 5 Sekunden bei Leerlauf |

Mutationen geben den aktuellen UI-Snapshot zurück. Spielaktionen benötigen `request_id`, `event_id`, `selection_token` und `match_id`.
Der geschützte UI-Snapshot enthält in `bout_record_warnings` die Teilnehmer-IDs
vollständiger Bilanzen mit abweichender Kampfanzahl.
Für Steueraktionen gilt `expected_revision`; Score, Satzstand und Counter verwenden stattdessen
`control_revision`. Alle Kontextwerte stammen aus dem aktuellen UI-Snapshot. `prepare` benötigt
zusätzlich `participant_1`, `participant_2`, `side_l` und `side_r` als IDs.
Config-Aktionen benötigen `request_id`, `expected_revision`, `event_id`,
`selection_token` und `data` mit den
jeweiligen Planfeldern; Status, Scores und Ergebnisse dürfen dort nicht gesetzt werden.
`config/matches/remove` erwartet `match_id` statt `data`. Die Aktion ist auf
geplante Spiele beschränkt. Ein entfernter Eintrag bleibt im Protokoll nachvollziehbar.
`start-planned` verwendet Teilnehmer 1 links und Teilnehmer 2 rechts und schreibt
die Auswahl und den Start gemeinsam. Ein anderes vorbereitetes oder laufendes
Spiel blockiert den Schnellstart.
Fehlt ein neueres Feld wie `club`, `fields`, `order`, `participant_fields`,
`official_roles`, `schedule_published` oder `timezone` in `data`, bleibt der
gespeicherte Wert erhalten. `participant_fields` ordnet kampfbezogene Werte je
Teilnehmer-ID zu, `official_roles` Referee-IDs eine Funktions-ID; die Funktion eines
entfernten Officials entfällt mit ihm.

Während ein Spiel vorbereitet ist oder läuft, ergeben `config/event` und
`config/play-areas` sowie Änderungen an Teilnehmern und Referees dieses Spiels **409**.
Andere Teilnehmer, Referees und geplante Spiele bleiben bearbeitbar. Teilnehmer und
Spielplan lassen sich auch als [CSV-Liste](#csv-listen-für-teilnehmer-und-spielplan) oder
[XLSX-Arbeitsmappe](#xlsx-arbeitsmappe) einlesen.

`result` bei `finish` und `result` enthält `winner_id` (Teilnehmer der Paarung oder
`null`), `method` (ID aus `sport_profile.result_methods` oder `null`), optional
`end_period`, `end_time` in Sekunden und `votes` je Teilnehmer-ID. Sieger oder Siegart
ist erforderlich. Ohne `result` endet ein Spiel wie bisher ohne Ergebnis.

### Einzelnes Spiel zurücksetzen (Issue #4)

`POST /api/v1/live/reset` verwendet denselben `MatchCommand` wie `finish`:
`request_id`, `event_id`, `selection_token`, `match_id` und `expected_revision`.
Nur das ausgewählte vorbereitete, laufende oder beendete Spiel ist zurücksetzbar.
Ein fremdes Spiel, veralteter Stand oder bereits `scheduled` ergibt **409**.
Wiederholung mit derselben Request-ID und demselben Inhalt ist sicher, auch nach Neustart.

Die Live-Antwort liefert danach `status: "scheduled"`, `left: null`, `right: null`,
`period: 1` und `period_info.code: "not_started"`. Die Paarung bleibt im Spielplan,
aber es gibt keine vorbereiteten Seiten. Nach erneutem `prepare` darf die Paarung
abweichen; Scores, Abschnittspunkte, Satzstand und Counter starten bei null. Andere Spiele bleiben unverändert.
`can_undo` und Undo berücksichtigen nur den aktuellen Spielversuch.

`match_reset` ist eine Undo-Grenze für den aktuellen Spielversuch. Archivierte
Ereignisse bleiben erhalten. Zur Weiterbearbeitung eines Endstands ohne Löschen der
Wettkampfdaten dient `reopen`.

Beispiel Score-Request (Werte immer aus aktuellem UI-Snapshot übernehmen):

```json
{
  "request_id": "66cf0c9b-2d91-4e8a-a67c-1cf0738d0be3",
  "event_id": "prague-2026",
  "selection_token": "91ba2d69-83a5-4ef8-acec-5c94b92de77d",
  "match_id": "match-001",
  "control_revision": 2,
  "participant_id": "bsc-praha",
  "side": "L",
  "delta": 1
}
```

Fehler: **422** bei ungültigen Feldern/Referenzen, **409** bei unzulässigem
Übergang oder veraltetem Zustand, **503** bei Speicherfehler. Nach 409 Zustand
neu laden und bewusst erneut bedienen; keine blinde Wiederholung mit neuer Revision.
Nach unklarer Transportantwort ist derselbe Request mit derselben ID wiederholbar.

Spiel- und Konfigurationsrequests werden auch nach Neustart anhand ihrer
`request_id` erkannt: Derselbe Inhalt wird nicht erneut gebucht; eine andere
Aktion mit derselben ID ergibt 409. Die Auswahlkennung schützt vor veralteten
Requests nach einem Veranstaltungswechsel, auch bei A → B → A.

Punkte-, Satz- und Counter-Buchungen mit derselben gültigen `control_revision` können
parallel addiert werden. Steueraktionen wie Seitenwechsel, Abschnittspause, Undo oder
Abschnittswechsel erhöhen diese Kontrollrevision und machen ältere Buchungen
ungültig. Die Event-Revision erhöht sich dagegen bei jeder Änderung.

`POST /api/v1/live/sets` verwendet dieselben Felder wie der Score-Request, mit
`delta: 1` oder `-1`. Die Satzerfassung muss im Profil aktiviert sein.
Score-Requests erlauben nur die konfigurierten `score_steps` mit positivem oder
negativem Vorzeichen; `0` und deaktivierte Punkteerfassung ergeben 422.

`POST /api/v1/live/counter` benötigt `request_id`, `event_id`, `selection_token`,
`match_id`, `control_revision`, `participant_id`, `counter_id`, die aktuelle `period`
und `delta` (−1 oder +1). Es verwendet wie Score **keine** `expected_revision`.
`POST /api/v1/live/period` benötigt `request_id`, `event_id`, `selection_token`,
`match_id`, `expected_revision` und die **Zielperiode** `period` (aktuell + 1).
Die Bestätigung erfolgt im Browser; der Server prüft Zustand, Revision und Profilgrenze.
`POST /api/v1/live/intermission` benötigt `request_id`, `event_id`, `selection_token`,
`match_id`, `expected_revision` und `intermission` (boolean). Setzen ist nur vor dem
letzten Abschnitt möglich; derselbe Zielwert wie der aktuelle ergibt 409.
WebSocket-Heartbeat: `{"heartbeat": true}`. Normale Nachrichten entsprechen
`GET /api/v1/tournament`. Nach spätestens etwa 14 Sekunden ohne Nachricht sperrt
die UI die Bedienung; erkannter Browser-Offline-Status sperrt sofort.

## CSV-Listen für Teilnehmer und Spielplan

Teilnehmer und Spielplan lassen sich für jede Sportart als CSV-Datei einlesen,
getrennt in zwei Listen. Operatoren und Admins dürfen das. Die Endpunkte verlangen bei
aktiviertem Auth eine Anmeldung und bei Mutationen CSRF-Schutz, denn die Listen
können nicht öffentliche Werte wie das Geburtsdatum enthalten. Die Bedienung im
Browser beschreibt die [Bedienungsanleitung](OPERATOR.md#listen-importieren-und-exportieren-excel-csv);
synthetische Beispiele liegen unter `examples/csv/`. Dieselben Spalten gibt es als
[XLSX-Arbeitsmappe](#xlsx-arbeitsmappe).

| Methode / Pfad | Bedeutung |
|---|---|
| `GET /api/v1/csv/participants`, `GET /api/v1/csv/matches` | Vorlage mit allen Spalten der aktiven Veranstaltung und dem aktuellen Stand; UTF-8 mit BOM, Semikolon als Trennzeichen |
| `POST /api/v1/csv/{kind}/preview` | Prüfung ohne Speichern; `event_id`, `selection_token`, `content` |
| `POST /api/v1/csv/{kind}` | Übernahme; zusätzlich `request_id`, `expected_revision` und `preview_token` aus der Vorschau |

`{kind}` ist `event`, `participants` oder `matches`. `content` enthält den
Dateiinhalt als Text mit höchstens 2 MiB.

### Veranstaltungs-CSV

`GET /api/v1/csv/event` liefert die Vorlage mit den gespeicherten Angaben.
[Beispieldatei](../examples/csv/veranstaltung.csv). Eine Datenzeile ohne ID,
mit den Spalten aus [Veranstaltungsangaben](#veranstaltungsangaben). Die Vorlage
enthält bei `sport` die eigene Eingabe. Ein leeres Feld lässt das Sportprofil gelten.

- Für eine neue Veranstaltung sendet die Oberfläche nur `content` an
  `POST /api/v1/csv/event/preview`. Die Antwort liefert unter `event` die geprüften
  Formularwerte. `name` und `date_from` sind nötig. Fehlt die Spalte `date_to`,
  gilt derselbe Tag. Das Speichern erfolgt über `event-catalog/create` als Admin.
- Für die aktive Veranstaltung gelten Vorschau und Übernahme wie bei den Listen.
  Die Auswahl bestimmt das Ziel. Fehlende Spalten bleiben unverändert, leere
  Zellen löschen optionale Angaben. Die Vorschau prüft auch den vorhandenen Spielplan.
  Ein vorbereitetes oder laufendes Spiel sperrt Änderungen der Veranstaltungsdaten;
  eine unveränderte Zeile bleibt zulässig.
- Spielplanfreigabe, Profil, Teilnehmer und Spiele sind keine Spalten dieser Datei.
  Sie bleiben bei einer Korrektur erhalten. Die folgenden ID-Regeln gelten nur für
  Teilnehmer und Spielplan.

### Dateiformat

- UTF-8, ein BOM am Anfang ist erlaubt. Trennzeichen ist Semikolon oder Komma; es
  gilt das in der Kopfzeile häufigere Zeichen. Werte mit Trennzeichen,
  Anführungszeichen oder Zeilenumbruch stehen in doppelten Anführungszeichen.
- Die erste Zeile enthält die Spaltennamen aus den Tabellen unten; die Reihenfolge ist
  beliebig. Unbekannte oder doppelte Spalten lehnen die Datei ab; Profilspalten
  gehören zum Sportprofil der Veranstaltung, die Meldung verweist darauf. Ganz leere
  Zeilen werden übersprungen.
- `id` ist Pflicht: Buchstaben, Ziffern, `-` und `_`, höchstens 80 Zeichen, am
  Anfang ein Buchstabe oder eine Ziffer. Eine vorhandene ID aktualisiert den Eintrag,
  eine neue legt ihn an. Ein Import löscht nichts.
- Fehlt eine Spalte, bleibt der gespeicherte Wert unverändert. Eine leere Zelle setzt
  den Standardwert, also leer, bei Platzhaltern „Noch offen“.
- Datum als `JJJJ-MM-TT` oder `TT.MM.JJJJ`, Uhrzeit als `HH:MM`, Zahlen mit Punkt
  oder Komma, etwa `74,5`.
- Verweise auf Play Area, Teilnehmer und Officials enthalten die ID oder einen
  eindeutigen Namen; Groß- und Kleinschreibung zählen dabei nicht. Ein unbekannter
  Name für Play Area oder Official legt den Eintrag an. Seine ID entsteht aus dem
  Namen: Kleinbuchstaben und Ziffern, Umlaute ohne Zeichen, sonst `-`, bei
  Gleichheit mit Zähler, etwa `Ring Süd` → `ring-sud`. Auswahlwerte und
  Funktionen enthalten die ID oder eine Bezeichnung in DE, EN oder CS.
- Die Vorlage schreibt Namen, wo sie eindeutig sind, sonst IDs; Auswahlwerte und
  Funktionen als ID, Zahlen mit Dezimalkomma.

Teilnehmerliste:

| Spalte | Inhalt |
|---|---|
| `id` | Pflicht |
| `name` | Name der Person oder Mannschaft; Pflicht für neue Teilnehmer |
| `short_name` | optional, höchstens 40 Zeichen |
| `country_code` | optional, zwei Buchstaben, etwa `DE` |
| `club` | optional, Verein oder Team |
| `logo_path` | optional, Pfad |
| Feld-ID | Teilnehmerfelder des Sportprofils, etwa `birth_date`, `height` oder `stance` beim Boxen; berechnete Felder wie `age` nicht |

Spielplan:

| Spalte | Inhalt |
|---|---|
| `id` | Pflicht |
| `order` | optional, Kampf- bzw. Spielnummer ab 1 |
| `date`, `time` | Pflicht für neue Spiele; das Datum liegt im Veranstaltungszeitraum |
| `play_area` | Pflicht für neue Spiele; Play Area, ein neuer Name legt sie an |
| `stage`, `stage_label`, `round`, `round_label` | optional, wie im Spiel-Editor |
| `participant_1`, `participant_2` | optional, vorhandene Teilnehmer; leer bedeutet offen |
| `placeholder_1`, `placeholder_2` | optional, Text für eine offene Paarung |
| `official_1`, `official_2`, … | optional, Referees; ein neuer Name legt den Referee an. Sind diese Spalten vorhanden, beschreiben sie die Besetzung vollständig |
| `official_role_1`, `official_role_2`, … | optional, Funktion aus dem Profil, etwa `referee`, `judge` oder `Ringrichter`; nur zusammen mit `official_N`. Fehlt die Spalte, bleibt die bisherige Funktion |
| Feld-ID | Spielfelder des Sportprofils, etwa `weight_category` |
| Feld-ID mit `_1` oder `_2` | kampfbezogene Werte von Teilnehmer 1 bzw. 2, etwa `weigh_in_1`; nur bei gesetztem Teilnehmer |

### Vorschau und Übernahme

Die Vorschau prüft jede Zeile wie die Konfigurationsformulare und speichert nichts.
Ihre Antwort nennt neue, geänderte und unveränderte Einträge; geänderte mit den
betroffenen Spalten, altem und neuem Wert:

```json
{
  "kind": "participants",
  "created": [{"line": 7, "id": "gina-gedacht", "label": "Gina Gedacht"}],
  "changed": [{"line": 2, "id": "alex-muster", "label": "Alex Muster",
               "changes": [{"column": "club", "old": "BC Korrigiert", "new": "BC Musterstadt"}]}],
  "unchanged": 4,
  "errors": [],
  "preview_token": "5d0c…"
}
```

Beim Spielplan nennen `play_areas` und `referees` die Namen der Play Areas und
Referees, die die Übernahme neu anlegt, sonst leere Listen.
`warnings` enthält bei einer abweichenden Kampfanzahl `line`, `id` und `message`.
Solche Hinweise verhindern die Übernahme nicht.
`errors` enthält höchstens 100 Einträge mit `line`, `column`, `value` und `message`;
`column` und `value` sind `null`, wenn die Meldung die ganze Zeile betrifft. Die
Meldungen sind deutsch; die Oberfläche übersetzt sie. Mit Fehlern antwortet die
Übernahme mit **422** `{"detail": "csv_invalid", "errors": […]}` und speichert nichts.
Hat sich der Stand seit der Vorschau so geändert, dass die Übernahme ein anderes
Ergebnis hätte, antwortet sie mit **409**; dann die Datei erneut prüfen. Spielaktionen
dazwischen, etwa Punkte, stören nicht. Die Übernahme liefert den UI-Snapshot;
dieselbe `request_id` wird nicht zweimal gebucht.

Regeln:

- Eine Datei gilt ganz oder gar nicht.
- Doppelte IDs in einer Datei sind ein Fehler. Ein neuer Teilnehmer, dessen Name schon
  unter einer anderen ID besteht, ebenfalls; dann die ID aus der Vorlage verwenden.
- Nur geplante Spiele ändern sich. Zeilen zu vorbereiteten, laufenden oder beendeten
  Spielen müssen unverändert sein. Scores und Ergebnisse stehen nie in der Liste und
  bleiben erhalten.
- Ist ein Spiel vorbereitet oder läuft, sind seine Teilnehmer und Officials gesperrt;
  alle anderen Einträge lassen sich importieren.

## XLSX-Arbeitsmappe

Veranstaltung, Teilnehmer und Spielplan lassen sich auch gemeinsam als
Excel-Arbeitsmappe herunterladen, bearbeiten und wieder einlesen. XLSX ist ein zweites
Format für genau die Spalten der [CSV-Listen](#csv-listen-für-teilnehmer-und-spielplan),
Profilspalten eingeschlossen: Prüfung, Fehlermeldungen und Übernahme sind dieselben.
Zugang wie bei CSV: Operatoren und Admins, mit Anmeldung und bei Mutationen mit
CSRF-Schutz. Beispiele liegen unter `examples/xlsx/`: die synthetische Boxveranstaltung
auf Deutsch, Blindenfußball aus dem Prag-Beispiel mit synthetischen Referees auf
Tschechisch und ein synthetisches Showdown-Turnier auf Englisch.
`.venv/bin/python -m tools.xlsx_examples` erzeugt sie neu.

| Methode / Pfad | Bedeutung |
|---|---|
| `GET /api/v1/xlsx?language=de&blank=false` | Arbeitsmappe der aktiven Veranstaltung; `language` ist `de`, `en` oder `cs` (Standard `de`). `blank=true` lässt Teilnehmer- und Spielzeilen weg; Kopfzeilen, Auswahllisten, Veranstaltungszeile und Druckansicht bleiben |
| `POST /api/v1/xlsx/preview` | Prüfung ohne Speichern; `event_id`, `selection_token`, `content` |
| `POST /api/v1/xlsx` | Übernahme; zusätzlich `request_id`, `expected_revision` und `preview_token` aus der Vorschau. Antwort: UI-Snapshot und `ignored_sheets` wie in der Vorschau |

`content` enthält die Datei als Base64 ohne `data:`-Präfix; die Datei darf höchstens
2 MiB groß sein. Ohne ausgewählte Veranstaltung antwortet der Download mit **409**.

### Aufbau der Arbeitsmappe

- Je Liste ein Blatt, benannt in der gewählten Sprache: Veranstaltung, Teilnehmer,
  Spielplan; Event, Participants, Schedule; Událost, Účastníci, Rozpis. Zeile 1 enthält
  lesbare Spaltentitel und ist fixiert: die Texte der Oberfläche, Profilfelder mit
  Profiltext und Einheit, Teilnehmer 1 und 2 mit den Rollen des Profils, etwa
  „Rote Ecke“. Ab Zeile 2 steht je Eintrag eine Zeile.
- Das versteckte Blatt `LiveScore` ordnet jedem Spaltentitel den technischen
  Spaltennamen zu und enthält die Auswahllisten. Der Import verwendet diese Zuordnung.
  Stattdessen darf Zeile 1 auch die technischen Spaltennamen der CSV-Liste enthalten.
  Blätter werden unter ihrem Namen in allen drei Sprachen und unter `event`,
  `participants` und `matches` erkannt; andere Blätter, auch die Druckansicht, liest der
  Import nicht. Vorschau und Übernahme nennen sie unter `ignored_sheets`, außer
  Druckansicht und `LiveScore`; das ist kein Fehler.
- Werte wie in der CSV-Vorlage: IDs, Datum (`JJJJ-MM-TT`), Uhrzeit (`HH:MM`) und Texte
  als Textzellen, Kampf- bzw. Spielnummer und Zahlenfelder als Zahl, Auswahlwerte und
  Funktionen mit ihrer Bezeichnung in der gewählten Sprache. Textspalten sind auch für
  ergänzte Zeilen als Text formatiert. Freitext, der mit `=`, `+`, `-` oder `@` beginnt,
  bleibt Text.
- Auswahllisten: Teilnehmer 1 und 2 aus der Namensspalte des Teilnehmerblatts,
  vorbereitet für mindestens 1000 Zeilen; Play Area, Officials, Funktionen und
  Auswahlfelder des Profils vom versteckten Blatt. Andere Eingaben, etwa eine ID oder
  eine neue Play Area, sind nach einer Warnung möglich.
- Die Druckansicht (Druckansicht, Print view, Tisková sestava) besteht nur aus Formeln
  über Veranstaltung, Spielplan und Teilnehmer: Nummer, Datum, Uhrzeit, Play Area (bei
  mehreren), Turnierphase und Runde (wenn das Profil Details zeigt), je Seite Name oder
  Platzhalter, Verein und die öffentlichen kampfbezogenen Werte, danach die öffentlichen
  Textfelder des Spiels. Zeile n + 2 zeigt Zeile n des Spielplans. Excel und LibreOffice
  rechnen sie bei jeder Änderung neu. Querformat, eine Seite breit, Titel- und
  Kopfzeilen wiederholt. Vorbereitet sind die vorhandenen Spiele und 30 weitere Zeilen;
  für mehr Spiele die letzte Zeile nach unten kopieren und den Druckbereich erweitern.

### Prüfung und Übernahme der Arbeitsmappe

- Die Vorschau prüft alle erkannten Blätter gemeinsam gegen eine Kopie des Stands, in
  der Reihenfolge Veranstaltung, Teilnehmer, Spielplan. Der Spielplan sieht also neue
  Teilnehmer derselben Datei und einen erweiterten Zeitraum. Die Übernahme speichert alles
  in einem Schritt oder nichts.
- Die Veranstaltungszeile wird dagegen gegen die vorhandenen Spiele geprüft, bevor der
  Spielplan derselben Datei gilt. Ein Import kann den Zeitraum deshalb erweitern, aber
  nicht so verschieben oder verkürzen, dass vorhandene Spiele außerhalb liegen, auch wenn
  die Datei diese Spiele verlegt („Spiel muss innerhalb der Veranstaltungsdaten
  liegen.“). Zum Verschieben zuerst einen Zeitraum über altes und neues Datum mit dem
  verlegten Spielplan übernehmen, danach den Zeitraum in einem zweiten Import verkürzen.
- Der Spielplan nennt Teilnehmer meist beim Namen. Ein Name, der vor der Übernahme genau
  einen Teilnehmer bezeichnete und keine Teilnehmer-ID ist, gilt als dessen ID. Berichtigt das
  Teilnehmerblatt einen Namen, bleibt der unveränderte Spielplan derselben Datei deshalb
  gültig. IDs, Namen neuer Teilnehmer derselben Datei und mehrdeutige Namen werden wie
  bei CSV aufgelöst; dort sind Teilnehmer und Spielplan getrennte Importe.
- Leere Blätter werden übersprungen. Enthält die Datei keine Liste mit Einträgen, ist sie
  keine lesbare Arbeitsmappe, enthält sie Makros (VBA-Projekt, makrofähige Mappe oder
  Excel-4-Makroblatt, erkannt an Dateiname oder Inhaltstyp), ein Blatt doppelt, entpackt
  mehr als 20 MiB oder in einem gelesenen Blatt Zellen hinter Zeile 5000 oder Spalte
  1000, auch nur formatierte, meldet die Vorschau einen Fehler ohne Blatt.
- Zellwerte werden wie CSV-Text gelesen: Datumswerte als `JJJJ-MM-TT`, Uhrzeiten als
  `HH:MM`, auch 00:00, ganze Zahlen ohne `.0`, Wahrheitswerte als `true` oder `false` wie
  in JSON. Eine Formel in einem Datenblatt ist ein Fehler („Ungültiger Wert.“), denn ihr
  gespeicherter Wert fehlt je nach Programm.
- Es gelten die Regeln der CSV-Listen: Fehlende Spalten bleiben unverändert, nichts wird
  gelöscht, Zeilen zu vorbereiteten, laufenden oder beendeten Spielen müssen unverändert
  sein, Teilnehmer und Officials eines laufenden Spiels sind gesperrt. Eine unverändert
  wieder eingelesene Mappe ist deshalb auch während eines Spiels zulässig; Ergebnisse
  bleiben erhalten.

Antwort der Vorschau, hier mit einer Korrektur, einem Fehler und einem selbst angelegten
Blatt „Notizen“:

```json
{
  "sheets": [
    {"sheet": "Veranstaltung", "kind": "event", "created": [], "changed": [], "unchanged": 1,
     "errors": [], "warnings": []},
    {"sheet": "Teilnehmer", "kind": "participants", "created": [],
     "changed": [{"line": 2, "id": "alex-muster", "label": "Alex Muster",
                  "changes": [{"column": "club", "old": "BC Musterstadt", "new": "BC Korrigiert"}]}],
     "unchanged": 3, "errors": [], "warnings": []},
    {"sheet": "Spielplan", "kind": "matches", "created": [], "changed": [], "unchanged": 2,
     "errors": [{"line": 4, "column": "date", "value": "2026-12-32",
                 "message": "Datum als JJJJ-MM-TT oder TT.MM.JJJJ angeben.",
                 "sheet": "Spielplan", "cell": "C4"}],
     "warnings": []}
  ],
  "ignored_sheets": ["Notizen"],
  "errors": [{"line": 4, "column": "date", "value": "2026-12-32",
              "message": "Datum als JJJJ-MM-TT oder TT.MM.JJJJ angeben.",
              "sheet": "Spielplan", "cell": "C4"}],
  "preview_token": "6d3e…"
}
```

`sheets` enthält die Blätter mit Einträgen in der Reihenfolge Veranstaltung,
Teilnehmer, Spielplan. Jeder Eintrag entspricht der Antwort der CSV-Vorschau und nennt
zusätzlich unter `sheet` den Blattnamen der Datei. `ignored_sheets` nennt die nicht
gelesenen Blätter in der Reihenfolge der Datei, sonst `[]`. `line` ist die Excel-Zeile. Fehler
nennen außerdem `sheet` und `cell`, die Zelle wie in Excel; `cell` ist `null`, wenn die
Meldung die ganze Zeile betrifft. `errors` auf oberster Ebene fasst alle Fehler zusammen,
zuerst solche ohne Blatt; bei ihnen sind `sheet`, `line`, `column`, `cell` und `value`
`null`. Mit Fehlern antwortet die Übernahme mit **422**
`{"detail": "xlsx_invalid", "errors": […]}` und speichert nichts. Ist die Vorschau
nicht mehr aktuell, antwortet sie mit **409**; dann die Datei erneut prüfen. Dieselbe
`request_id` wird nicht zweimal gebucht.

## Veranstaltungskatalog-API

| Methode / Pfad | Bedeutung |
|---|---|
| `GET /api/v1/event-catalog` | `items` mit IDs, Veranstaltungsdaten, Anzahlen und `reset_available`; aktive ID und Auswahlkennung |
| `GET /api/v1/event-catalog/active` | `active_event_id` und `selection_token` |
| `POST /api/v1/event-catalog/create` | neue Veranstaltung; `event` mit Veranstaltungsdaten. Die Oberfläche verlangt ein Bibliotheksprofil und sendet dessen Kopie als `event.sport_profile`; ohne Profil angelegte Veranstaltungen bleiben zulässig. Für `operator` muss das Profil unverändert aus der Bibliothek stammen, sonst `403` |
| `POST /api/v1/event-catalog/select` | auswählen; Ziel-`event_id` und bisheriger `selection_token` |
| `POST /api/v1/event-catalog/import/preview` | `json_text` und optionale `event_id`; vollständig validierte Vorschau, `collision`, `preview_token`, `bout_record_warnings` (Teilnehmer mit abweichender Kampfanzahl) |
| `POST /api/v1/event-catalog/import` | bestätigter Import mit `json_text`, Vorschau-`event_id`, `preview_token`, `as_new` (Default false). Legt immer eine Veranstaltung an und überschreibt keine; das Profil der Datei kommt mit |
| `POST /api/v1/event-catalog/replace` | nur Admin: vorhandene Veranstaltung durch geprüfte Datei ersetzen; `json_text`, `event_id`, `preview_token` aus der Vorschau |
| `POST /api/v1/event-catalog/reset` | nur Admin: Veranstaltung `event_id` aus der gespeicherten Importdatei neu einlesen |
| `GET /api/v1/event-catalog/{event_id}/export` | Download einer einzelnen portablen State-JSON |

`create`, `select`, bestätigter `import`, `replace` und `reset` benötigen außerdem `request_id` und
`catalog_session`. Antworten sind aktuelle UI-Snapshots; Create/Import liefern
zusätzlich `created_event_id`. Anlage und Import aktivieren die Veranstaltung
nicht automatisch. Preview benötigt keine Request-ID und hat keine Seiteneffekte.
Fehlerhafte Syntax/States ergeben 422, ID-/Kontext-/Vorschaukonflikte 409,
Schreibfehler 503, Export einer unbekannten ID 404. Das aktuelle Event wird auch
bei fehlgeschlagenem Import oder Wechsel nicht verändert.

`catalog_session` stammt aus `stream_id`. Wiederholte Katalogrequests werden nur
innerhalb desselben Serverstarts erkannt; nach Neustart werden alte Requests
abgewiesen. Vor einem erneuten Import oder Anlegen die Liste prüfen.

Der UI-Snapshot enthält zusätzlich `active_event_id`, `selection_token`, `catalog`,
`stream_id` und `stream_revision`. Diese Felder gehören nicht zur exportierten
Veranstaltungsdatei ; die Live-API liefert den entsprechenden Kontext unter `source`.

`stream_id` kennzeichnet den Serverstart, `stream_revision` die Reihenfolge
aller Änderungen seit diesem Start. Browser verwenden beides, um veraltete
HTTP-/WebSocket-Antworten zu verwerfen. Der WebSocket liefert vollständige
Snapshots, keine Änderungsfragmente.

## Anmeldung eigener Clients

Für den öffentlichen Live-Abruf ist dieser Ablauf nicht erforderlich.
Bei aktiviertem Auth benötigen geschützte Endpunkte eine Cookie-Session:

1. `GET /api/auth/session` liefert vor dem Login `csrf_token` und setzt ein
   Login-Cookie. Cookie und Token gemeinsam behalten.
2. `POST /login` mit `username` und `password` als JSON sowie `X-CSRF-Token`
   senden und das neue Session-Cookie übernehmen.
3. `GET /api/auth/session` erneut abrufen. Das nun gelieferte CSRF-Token wird
   für alle Mutationen benötigt, einschließlich `POST /logout`.

Ein mitgesendeter `Origin` muss zum `Host` passen. WebSockets verlangen eine
gültige Session und einen passenden Origin. Fehlende Anmeldung ergibt 401,
fehlende Rechte oder ungültiges CSRF-Token 403. Nach 10 Fehlversuchen eines
Clients in 5 Minuten, oder 100 aller Clients zusammen, antwortet `POST /login`
mit 429 (`login_limited`); erfolgreiche Anmeldungen zählen nicht, siehe
[Anmeldelimit](INSTALLATION.md#benutzer-und-passwörter).
Ist die Anmeldung mangels gültiger Kontendatei gesperrt, antworten alle nicht
öffentlichen Pfade und `POST /login` mit 503 (`auth_locked`);
`GET /api/v1/live` und `GET /api/version` bleiben erreichbar.
`GET /api/auth/session` meldet dann `locked: true`.
Ein Admin mit Startpasswort kann zunächst nur dessen Änderung durchführen.

`GET /api/auth/users` liefert dem Admin beide festen Konten mit Rolle,
`configured` (Konto eingerichtet) und `default_password` (Startpasswort aktiv).
`POST /api/auth/password` erwartet `username`, `password`, `repeat` und den
CSRF-Header. Liegt die Länge außerhalb der Grenzen (`password_min_length`,
`password_max_length` in `GET /api/auth/session` für Admins), antwortet der
Dienst mit 422 `password_length`. Bei eigener Änderung meldet `reauthenticate: true` den nötigen
erneuten Login. [Passwörter und Betrieb](INSTALLATION.md#benutzer-und-passwörter).

## Sportprofile wählen und verwalten

Die normale Einrichtung erfolgt über die Weboberfläche. Für Integrationen:

- `GET /api/v1/sport-profiles`: `revision`, `profiles` mit `id` und `profile`;
  zusätzlich `event_profiles` als unabhängige Vorlagen aus Veranstaltungen.
- `POST /api/v1/sport-profiles/save`: `id`, `profile`, `request_id`,
  `catalog_session` und `expected_revision` der **Bibliothek**. Neue ID legt ein Profil an,
  vorhandene ID bearbeitet es.
- `POST /api/v1/sport-profiles/delete`: dieselben Kontrollfelder, ohne `profile`.
- `POST /api/v1/config/sport-profile`: übliche Veranstaltungskontext- und
  Revisionsfelder, `data: {"sport_profile": {…}}` oder `null`. Speichert eine Kopie;
  kein dauerhafter Verweis auf ein Bibliotheksprofil.

Rechte (seit #64), Mutationen jeweils mit CSRF-Schutz:

- `GET /api/v1/sport-profiles`: `operator` und `admin`.
- `POST /api/v1/sport-profiles/save` und `/delete`: nur `admin`.
- `POST /api/v1/config/sport-profile`: `admin` mit beliebigem Profil. `operator` nur mit
  einem unveränderten Bibliotheksprofil (sonst `403`), nicht während ein Spiel
  vorbereitet ist oder läuft (`409`). Felder, die in der Veranstaltung privat sind,
  bleiben dabei privat: Die Übernahme durch einen Bediener macht nichts öffentlicher.
- Über `config/event` ändert ein `operator` kein Profil (`403`).
- Anlegen (`create`, Profil nur aus der Bibliothek) und Import als neue Veranstaltung
  (`import/preview`, `import`) dürfen `operator` und `admin`; Ersetzen (`replace`) und
  Zurücksetzen (`reset`) nur `admin`. Auswahl, Export, Detailpflege, CSV-Listen,
  XLSX-Arbeitsmappe und Live-Bedienung stehen beiden Rollen offen.

Bibliothek und Veranstaltung haben getrennte Revisionen. Speichern ist atomar;
`409` verhindert das Überschreiben eines inzwischen geänderten Profils. Änderungen
an der Bibliothek ändern keine Veranstaltungsdaten. Eine Veranstaltungskopie erlaubt
Text-, Anzeige- und Schwellenpflege auch während des Wettkampfs; verwendete Strukturänderungen
werden mit `409` abgewiesen. [Änderungsregeln](OPERATOR.md#sportprofile-verwalten-admin).
