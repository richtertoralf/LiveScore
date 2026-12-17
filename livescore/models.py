from datetime import date as Date, time as Time, datetime
import re
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator


ID = Annotated[str, Field(pattern=r"^[a-zA-Z0-9][a-zA-Z0-9_-]{0,79}$")]
Text = Annotated[str, Field(min_length=1, max_length=200)]
Count = Annotated[int, Field(strict=True, ge=0)]
Status = Literal["scheduled", "ready", "live", "paused", "finished"]


class Model(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


Language = Literal["de", "en", "cs"]


class ProfileLabels(Model):
    name: str = Field(default="", max_length=200)
    period_label: str = Field(default="", max_length=200)
    break_label: str = Field(default="", max_length=200)
    hint: str = Field(default="", max_length=500)
    score_label: str = Field(default="", max_length=200)
    sets_label: str = Field(default="", max_length=200)


class CounterLabels(Model):
    label: str = Field(default="", max_length=200)
    warning_label: str = Field(default="", max_length=200)
    critical_label: str = Field(default="", max_length=200)


class CounterDefinition(Model):
    id: ID
    label: Text
    scope: Literal["participant"] = "participant"
    reset_each_period: bool = Field(default=True, strict=True)
    enabled: bool = Field(default=True, strict=True)
    warning_at: Count | None = None
    critical_at: Count | None = None
    warning_label: str = Field(default="", max_length=200)
    critical_label: str = Field(default="", max_length=200)
    translations: dict[Language, CounterLabels] = Field(default_factory=dict)

    @model_validator(mode="after")
    def thresholds(self):
        if self.warning_at is not None and self.critical_at is not None and self.warning_at >= self.critical_at:
            raise ValueError("Warnschwelle muss unter der kritischen Schwelle liegen.")
        return self


class Choice(Model):
    """Auswahlwert mit stabiler ID und Bezeichnungen in DE/EN/CS."""
    id: ID
    labels: dict[Language, Text]

    @model_validator(mode="after")
    def languages(self):
        if set(self.labels) != {'de', 'en', 'cs'}:
            raise ValueError('Auswahlwerte benötigen Bezeichnungen in DE, EN und CS.')
        return self


class FieldLabels(Model):
    label: Text


class FieldDefinition(Model):
    """Profilfeld: Bedeutung und Sichtbarkeit eines Werts, keine Wettkampfregel."""
    id: ID
    target: Literal["participant", "match", "match_participant"]
    type: Literal["text", "number", "date", "age", "choice"]
    unit: str = Field(default="", max_length=20)
    public: bool = Field(default=False, strict=True)
    # Nur bei `age`: privates Datumsfeld desselben Ziels.
    source: ID | None = None
    options: list[Choice] = Field(default_factory=list)
    translations: dict[Language, FieldLabels]

    @model_validator(mode="after")
    def consistent(self):
        if set(self.translations) != {'de', 'en', 'cs'}:
            raise ValueError('Profilfelder benötigen Bezeichnungen in DE, EN und CS.')
        if (self.type == 'choice') != bool(self.options):
            raise ValueError('Nur Auswahlfelder haben Optionen, und sie benötigen mindestens eine.')
        if len({option.id for option in self.options}) != len(self.options):
            raise ValueError('Options-IDs müssen eindeutig sein.')
        if (self.type == 'age') != (self.source is not None):
            raise ValueError('Nur Altersfelder haben ein Quelldatum, und sie benötigen eines.')
        return self


# Werte der Profilfelder; die Bedeutung legt die Felddefinition fest.
FieldValue = (Annotated[str, Field(min_length=1, max_length=200)] | Annotated[int, Field(strict=True)]
              | Annotated[float, Field(strict=True, allow_inf_nan=False)])
ISO_DATE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
BOUT_COUNTS = ('total_bouts', 'wins', 'losses', 'draws')
BOUT_COUNT_ERROR = 'Kampfstatistik benötigt nichtnegative ganze Zahlen.'
BOUT_TOTAL_WARNING = 'Kampfanzahl stimmt nicht mit der Summe aus Siegen, Niederlagen und Unentschieden überein.'


def bout_total_mismatch(fields):
    return all(isinstance(fields.get(key), int) for key in BOUT_COUNTS) and (
        fields['total_bouts'] != sum(fields[key] for key in BOUT_COUNTS[1:]))


class ProfileRole(Model):
    id: ID
    labels: dict[Language, Text]

    @model_validator(mode="after")
    def languages(self):
        if set(self.labels) != {'de', 'en', 'cs'}:
            raise ValueError('Teilnehmerrollen benötigen Bezeichnungen in DE, EN und CS.')
        return self


class SportProfile(Model):
    # Optional descriptive metadata; never selects program logic.
    sport: Text = "generic"
    ruleset: str = Field(default="", max_length=200)
    periods: int = Field(default=1, strict=True, ge=1)
    period_label: Text = "Abschnitt"
    counters: list[CounterDefinition] = Field(default_factory=list)
    translations: dict[Language, ProfileLabels] = Field(default_factory=dict)
    score_mode: Literal["total", "period", "none"] = "total"
    score_steps: list[Annotated[int, Field(strict=True, ge=1)]] = Field(default_factory=lambda: [1], min_length=1, max_length=8)
    sets_enabled: bool = Field(default=False, strict=True)
    # Fixed roles belong to the planned pair, never to the current screen side.
    roles: dict[Literal["participant_1", "participant_2"], ProfileRole] = Field(default_factory=dict)
    show_details: bool = Field(default=True, strict=True)
    show_officials: bool = Field(default=True, strict=True)
    fields: list[FieldDefinition] = Field(default_factory=list)
    result_methods: list[Choice] = Field(default_factory=list)
    official_roles: list[Choice] = Field(default_factory=list)
    # Only the wording of the pages: "match" (Spiel, Match) or "bout" (Kampf, Bout); never selects program logic.
    match_term: Literal["match", "bout"] = "match"

    @model_validator(mode="after")
    def unique_counters(self):
        if len({c.id for c in self.counters}) != len(self.counters):
            raise ValueError("Counter-IDs müssen eindeutig sein.")
        fields = {f.id: f for f in self.fields}
        if len(fields) != len(self.fields):
            raise ValueError("Feld-IDs müssen eindeutig sein.")
        for definition in self.fields:
            source = fields.get(definition.source) if definition.source else None
            if definition.source and (source is None or source.type != 'date' or source.target != definition.target):
                raise ValueError("Altersfelder benötigen ein Datumsfeld desselben Ziels.")
        for items in (self.result_methods, self.official_roles):
            if len({item.id for item in items}) != len(items):
                raise ValueError("Siegarten und Funktionen benötigen eindeutige IDs.")
        if len(set(self.score_steps)) != len(self.score_steps):
            raise ValueError("Punkteschritte müssen eindeutig sein.")
        if self.roles and (set(self.roles) != {"participant_1", "participant_2"}
                           or len({role.id for role in self.roles.values()}) != 2):
            raise ValueError("Beide Teilnehmerrollen benötigen Bezeichnungen in DE, EN und CS.")
        return self


class Event(Model):
    name: Text
    date_from: Date
    date_to: Date
    location: str = Field(default="", max_length=200)
    sport: str = Field(default="", max_length=200)
    organizer: str = Field(default="", max_length=200)
    start_time: str | None = Field(default=None, pattern=r"^([01][0-9]|2[0-3]):[0-5][0-9]$")
    organizer_logo_path: str = Field(default="", max_length=500)
    logo_path: str = Field(default="", max_length=500)
    score_label: Text = "Score"
    sport_profile: SportProfile | None = None
    # Öffentlicher Spielplan erst nach ausdrücklicher Freigabe.
    schedule_published: bool = Field(default=False, strict=True)
    # IANA-Name der Zeitzone für Datum und Uhrzeit des Spielplans, etwa Europe/Berlin.
    timezone: str | None = Field(default=None, max_length=64,
                                 pattern=r"^[A-Za-z][A-Za-z0-9_+-]*(?:/[A-Za-z0-9_+-]+){0,2}$")

    @model_validator(mode="after")
    def dates(self):
        if self.date_to < self.date_from:
            raise ValueError("Enddatum liegt vor dem Startdatum.")
        return self


class PlayArea(Model):
    id: ID
    label: Text


class CountryModel(Model):
    country_code: str = Field(default="", pattern=r"^(?:[A-Z]{2})?$")

    @field_validator("country_code", mode="before")
    @classmethod
    def normalize_country(cls, value):
        return value.strip().upper() if isinstance(value, str) else value


class Referee(CountryModel):
    id: ID
    name: Text


class Participant(CountryModel):
    id: ID
    name: Text
    short_name: str = Field(default="", max_length=40)
    logo_path: str = Field(default="", max_length=500)
    club: str = Field(default="", max_length=200)
    fields: dict[ID, FieldValue] = Field(default_factory=dict)


class MatchPlan(Model):
    id: ID
    date: Date
    time: Time
    play_area_id: ID
    round: str = Field(default="", max_length=200)
    # Turnierphase laut Spielleitung, z. B. „Gruppenphase“; getrennt von round (Gruppe/Spielrunde).
    stage: str = Field(default="", max_length=200)
    # Optionale englische Anzeigetexte; leer = bekannte Zuordnung oder nicht verfügbar.
    stage_label: str = Field(default="", max_length=200)
    round_label: str = Field(default="", max_length=200)
    participant_1: ID | None = None
    participant_2: ID | None = None
    placeholder_1: str = Field(default="Noch offen", max_length=200)
    placeholder_2: str = Field(default="Noch offen", max_length=200)
    officials: list[ID] = Field(default_factory=list)
    # Kampf- bzw. Spielnummer laut Ausschreibung; unabhängig von der Listenposition.
    order: int | None = Field(default=None, strict=True, ge=1)
    fields: dict[ID, FieldValue] = Field(default_factory=dict)
    # Kampfbezogene Teilnehmerwerte je Teilnehmer-ID, nie je Bildschirmseite.
    participant_fields: dict[ID, dict[ID, FieldValue]] = Field(default_factory=dict)
    # Referee-ID → Funktions-ID aus sport_profile.official_roles.
    official_roles: dict[ID, ID] = Field(default_factory=dict)


class MatchResult(Model):
    """Vom Bediener bestätigtes Ergebnis; LiveScore ermittelt keinen Sieger."""
    winner_id: ID | None = None
    method: ID | None = None
    end_period: int | None = Field(default=None, strict=True, ge=1)
    # Sekunden seit Beginn von end_period, nur bei vorzeitigem Ende und von Hand erfasst.
    end_time: Count | None = None
    votes: dict[ID, Count] = Field(default_factory=dict)

    @model_validator(mode="after")
    def meaningful(self):
        if self.winner_id is None and self.method is None:
            raise ValueError("Ergebnis benötigt einen Sieger oder eine Siegart.")
        return self


class Match(MatchPlan):
    status: Status = "scheduled"
    side_l: ID | None = None
    side_r: ID | None = None
    scores: dict[ID, Count] = Field(default_factory=dict)
    control_revision: Count = 0
    period: int = Field(default=1, strict=True, ge=1)
    # Pause zwischen `period` und dem nächsten Abschnitt (z. B. Halbzeitpause), unabhängig von paused.
    intermission: bool = Field(default=False, strict=True)
    counters: dict[ID, dict[ID, dict[str, Count]]] = Field(default_factory=dict)
    period_scores: dict[str, dict[ID, Count]] = Field(default_factory=dict)
    sets_won: dict[ID, Count] = Field(default_factory=dict)
    result: MatchResult | None = None


class ActionEvent(Model):
    id: str
    type: str
    timestamp: datetime
    revision: Count
    request_id: str
    signature: str
    match_id: ID | None = None
    participant_id: ID | None = None
    delta: int | None = Field(default=None, strict=True)
    undone: bool = False
    undo_of: str | None = None
    counter_id: ID | None = None
    period: int | None = Field(default=None, strict=True, ge=1)


class State(Model):
    schema_version: Literal[1] = 1
    revision: Count = 0
    event: Event | None = None
    play_areas: list[PlayArea] = Field(default_factory=list)
    participants: list[Participant] = Field(default_factory=list)
    referees: list[Referee] = Field(default_factory=list)
    matches: list[Match] = Field(default_factory=list)
    active_match_id: ID | None = None
    events: list[ActionEvent] = Field(default_factory=list)

    def point_events(self, match_id):
        """Punkte- und Satzaktionen des aktuellen Spielversuchs, neueste zuerst."""
        for event in reversed(self.events):
            if event.match_id != match_id:
                continue
            if event.type == "match_reset":
                break
            if event.type in ("score", "sets"):
                yield event

    @model_validator(mode="after")
    def invariants(self):
        for items in (self.play_areas, self.participants, self.referees, self.matches):
            if len({item.id for item in items}) != len(items):
                raise ValueError("IDs müssen je Kategorie eindeutig sein.")
        areas = {a.id for a in self.play_areas}
        people = {p.id for p in self.participants}
        referees = {r.id for r in self.referees}
        profile = self.event.sport_profile if self.event else None
        definitions = {c.id: c for c in profile.counters} if profile else {}
        field_definitions = {f.id: f for f in profile.fields} if profile else {}

        def check_fields(values, target):
            for key, value in values.items():
                definition = field_definitions.get(key)
                if definition is None or definition.target != target or definition.type == 'age':
                    raise ValueError("Ein Feldwert ist im Sportprofil nicht vorgesehen.")
                valid = {
                    'number': not isinstance(value, str),
                    'text': isinstance(value, str),
                    'date': isinstance(value, str) and bool(ISO_DATE.match(value)),
                    'choice': isinstance(value, str) and value in {o.id for o in definition.options},
                }[definition.type]
                if valid and definition.type == 'date':
                    try:
                        Date.fromisoformat(value)
                    except ValueError:
                        valid = False
                if not valid:
                    raise ValueError("Ein Feldwert passt nicht zur Felddefinition.")
                if target == 'participant' and definition.type == 'number' and key in BOUT_COUNTS:
                    if not isinstance(value, int) or value < 0:
                        raise ValueError(BOUT_COUNT_ERROR)

        for participant in self.participants:
            check_fields(participant.fields, 'participant')
        roles = {r.id for r in profile.official_roles} if profile else set()
        methods = {m.id for m in profile.result_methods} if profile else set()
        for match in self.matches:
            if len(set(match.officials)) != len(match.officials):
                raise ValueError("Officials dürfen im selben Spiel nicht doppelt vorkommen.")
            if not set(match.officials) <= referees:
                raise ValueError("Officials müssen bekannte Referees sein.")
            if not set(match.official_roles) <= set(match.officials) or not set(match.official_roles.values()) <= roles:
                raise ValueError("Funktionen gehören zu Officials des Spiels und zum Sportprofil.")
            check_fields(match.fields, 'match')
            if not set(match.participant_fields) <= people:
                raise ValueError("Kampfbezogene Werte benötigen bekannte Teilnehmer.")
            for values in match.participant_fields.values():
                check_fields(values, 'match_participant')
            if self.event is None or not self.event.date_from <= match.date <= self.event.date_to:
                raise ValueError("Spiel muss innerhalb der Veranstaltungsdaten liegen.")
            if match.play_area_id not in areas:
                raise ValueError("Unbekannte Play Area.")
            pair = [p for p in (match.participant_1, match.participant_2) if p is not None]
            if len(set(pair)) != len(pair) or not set(pair) <= people:
                raise ValueError("Paarung benötigt verschiedene, bekannte Teilnehmer.")
            if match.period > (profile.periods if profile else 1):
                raise ValueError("Abschnitt liegt außerhalb des Sportprofils.")
            if not set(match.counters) <= definitions.keys():
                raise ValueError("Unbekannter Counter im Spiel.")
            for values in match.counters.values():
                if not set(values) <= set(pair):
                    raise ValueError("Counter müssen Teilnehmern der Paarung gehören.")
                for history in values.values():
                    for period, value in history.items():
                        if (not period.isascii() or not period.isdigit() or str(int(period)) != period
                                or not 1 <= int(period) <= profile.periods):
                            raise ValueError("Ungültiger Counter-Abschnitt.")
                        if value and (int(period) > match.period or match.status in ("scheduled", "ready")):
                            raise ValueError("Zukünftige oder noch nicht gestartete Abschnitte müssen null sein.")
            if match.status in ("scheduled", "ready") and match.period != 1:
                raise ValueError("Vor Spielbeginn muss der Abschnitt 1 sein.")
            if match.intermission and (match.status not in ("live", "paused")
                                       or match.period >= (profile.periods if profile else 1)):
                raise ValueError("Pause zwischen Abschnitten nur im laufenden Spiel vor dem letzten Abschnitt.")
            if match.status == "scheduled":
                if match.side_l is not None or match.side_r is not None or match.scores:
                    raise ValueError("Geplantes Spiel darf noch keinen Live-Zustand haben.")
            elif (len(pair) != 2 or set(pair) != {match.side_l, match.side_r}
                  or set(match.scores) != set(pair)):
                raise ValueError("Seiten und Scores müssen zur Paarung gehören.")
            if match.status == "ready" and any(match.scores.values()):
                raise ValueError("Vor Spielbeginn müssen Scores null sein.")
            mode = profile.score_mode if profile else "total"
            if mode == "none" and any(match.scores.values()):
                raise ValueError("Ohne Punkteerfassung müssen Scores null sein.")
            if mode != "period" and match.period_scores:
                raise ValueError("Abschnittspunkte benötigen abschnittsbezogene Punkteerfassung.")
            for period, scores in match.period_scores.items():
                if (not period.isascii() or not period.isdigit() or str(int(period)) != period
                        or not 1 <= int(period) <= match.period or set(scores) != set(pair)):
                    raise ValueError("Ungültiger Abschnitt oder Teilnehmer in Abschnittspunkten.")
                if match.status in ("scheduled", "ready") and any(scores.values()):
                    raise ValueError("Abschnittspunkte müssen vor Spielbeginn null sein.")
            if mode == "period" and match.status != "scheduled":
                if match.period_scores.get(str(match.period)) != match.scores:
                    raise ValueError("Aktuelle Abschnittspunkte müssen zum Score passen.")
            if (match.sets_won and (not profile or not profile.sets_enabled
                                    or set(match.sets_won) != set(pair))):
                raise ValueError("Satzstand benötigt aktivierte Satzerfassung und die aktuelle Paarung.")
            if match.status in ("scheduled", "ready") and any(match.sets_won.values()):
                raise ValueError("Satzstand muss vor Spielbeginn null sein.")
            if match.result is not None:
                result = match.result
                if match.status != "finished":
                    raise ValueError("Ein Ergebnis gehört nur zu einem beendeten Spiel.")
                if ((result.winner_id is not None and result.winner_id not in pair)
                        or not set(result.votes) <= set(pair)):
                    raise ValueError("Sieger und Stimmen gehören zur Paarung.")
                if result.method is not None and result.method not in methods:
                    raise ValueError("Unbekannte Siegart.")
                if result.end_period is not None and result.end_period > (profile.periods if profile else 1):
                    raise ValueError("Abschnitt des Kampfendes liegt außerhalb des Sportprofils.")
            if match.status in ("ready", "live", "paused") and match.id != self.active_match_id:
                raise ValueError("Nur das ausgewählte Spiel darf aktiv sein.")
        if self.active_match_id is not None and self.active_match_id not in {m.id for m in self.matches}:
            raise ValueError("Unbekanntes aktives Spiel.")
        # Imported history must remain safe for the existing score-Undo operation.
        if len({e.id for e in self.events}) != len(self.events) or len({e.request_id for e in self.events}) != len(self.events):
            raise ValueError("Ereignis- und Request-IDs müssen eindeutig sein.")
        undo_scores = {m.id: dict(m.scores) for m in self.matches}
        undo_periods = {m.id: {p: dict(s) for p, s in m.period_scores.items()} for m in self.matches}
        undo_sets = {m.id: dict(m.sets_won) for m in self.matches}
        reset_matches = set()
        removed_matches = set()
        for event in reversed(self.events):
            if event.type == "match_removed":
                if event.match_id is None or event.match_id in undo_scores or event.match_id in removed_matches:
                    raise ValueError("Das entfernte Spiel darf nicht mehr im Spielplan stehen.")
                removed_matches.add(event.match_id)
                reset_matches.add(event.match_id)
                continue
            if event.type == "match_reset":
                if event.match_id not in undo_scores and event.match_id not in removed_matches:
                    raise ValueError("Reset-Ereignis benötigt ein gültiges Spiel.")
                reset_matches.add(event.match_id)
            if event.type not in ("score", "sets"):
                continue
            if ((event.match_id not in undo_scores and event.match_id not in removed_matches)
                    or event.participant_id not in people
                    or event.delta is None or event.delta == 0
                    or (event.type == "sets" and abs(event.delta) != 1)):
                raise ValueError("Punkte-Ereignis benötigt gültiges Spiel, Teilnehmer und delta ungleich null.")
            # Previous attempts remain auditable, but no longer describe current scores/pairing.
            if event.match_id in reset_matches:
                continue
            if event.type == "score" and profile and profile.score_mode == "none":
                raise ValueError("Punkte-Ereignisse benötigen aktivierte Punkteerfassung.")
            scores = undo_sets[event.match_id] if event.type == "sets" else (
                undo_periods[event.match_id].get(str(event.period), {}) if profile and profile.score_mode == "period"
                else undo_scores[event.match_id])
            if event.participant_id not in scores:
                raise ValueError("Punkte-Ereignis gehört nicht zum aktuellen Spielversuch.")
            if not event.undone:
                scores[event.participant_id] -= event.delta
                if scores[event.participant_id] < 0:
                    raise ValueError("Score-Ereignisse passen nicht zum gespeicherten Ergebnis (Undo wäre negativ).")
        return self
