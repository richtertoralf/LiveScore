import asyncio
from datetime import date, datetime, timezone
import hashlib
import json
import re
from uuid import uuid4

from . import storage
from .models import ActionEvent, Event, Match, MatchPlan, MatchResult, Participant, PlayArea, Referee, SportProfile, State
from .models import BOUT_COUNTS, bout_total_mismatch
from .profiles import display_profile, structure


class Conflict(Exception):
    pass


def current_match(state):
    return next((m for m in state.matches if m.id == state.active_match_id), None)


def counter_value(match, definition, participant_id):
    history = match.counters.get(definition.id, {}).get(participant_id, {})
    if definition.reset_each_period:
        return history.get(str(match.period), 0)
    # A missing period in a portable sparse state inherits the last known value.
    previous = max((int(p) for p in history if int(p) <= match.period), default=0)
    return history.get(str(previous), 0)


def counter_level(definition, value):
    if definition.critical_at is not None and value >= definition.critical_at:
        return "critical"
    if definition.warning_at is not None and value >= definition.warning_at:
        return "warning"
    return "normal"


def initialize_period(match, profile):
    if profile:
        for definition in profile.counters:
            for pid in (match.participant_1, match.participant_2):
                if pid:
                    value = counter_value(match, definition, pid)
                    match.counters.setdefault(definition.id, {}).setdefault(pid, {})[str(match.period)] = value


def prepare_match(match, profile, participant_1, participant_2, side_l, side_r):
    match.participant_1, match.participant_2 = participant_1, participant_2
    match.side_l, match.side_r = side_l, side_r
    match.scores = {participant_1: 0, participant_2: 0}
    match.counters = {}
    match.period_scores = {"1": dict(match.scores)} if profile and profile.score_mode == "period" else {}
    match.sets_won = dict(match.scores) if profile and profile.sets_enabled else {}
    initialize_period(match, profile)
    match.status = "ready"


# Bekannte Bezeichnungen der Spielleitung → stabiler Code und englische Anzeige.
# Unbekannte Werte werden nicht übersetzt (code/label_en null). Vergleich ohne Groß-/Kleinschreibung.
KNOWN_TERMS = {
    "gruppenphase": ("group_stage", "Group stage"),
    "play-offs": ("play_offs", "Play-offs"),
    "semi final #1": ("semi_final_1", "Semi-final 1"),
    "semi final #2": ("semi_final_2", "Semi-final 2"),
    "match for place 5th": ("fifth_place_match", "5th-place match"),
    "bronze medal match": ("bronze_medal_match", "Bronze medal match"),
    "gold medal match": ("gold_medal_match", "Gold medal match"),
}
GROUP = re.compile(r"^gruppe ([a-z])$")


def term(value, label_en=""):
    """Originalwert, Code und englisches Label; null, wenn keine Angabe vorhanden ist."""
    if not value:
        return None
    key = value.casefold()
    group = GROUP.match(key)
    code, label = KNOWN_TERMS.get(key) or (
        (f"group_{group[1]}", f"Group {group[1].upper()}") if group else (None, None))
    return dict(code=code, name=value, label_en=label_en or label)


def period_info(match, profile):
    if match.status in ("scheduled", "ready"):
        code = "not_started"
    elif match.status == "finished":
        code = "finished"
    elif match.intermission:
        code = f"intermission_after_{match.period}"
    else:
        code = f"period_{match.period}"
    display = display_profile(profile or SportProfile())
    period_labels = {lang: (f"{text['period_label']} {match.period}" if lang == 'en'
                            else f"{match.period}. {text['period_label']}")
                     for lang, text in display['translations'].items()}
    labels = {lang: text['break_label'] if match.intermission else period_labels[lang]
              for lang, text in display['translations'].items()}
    return dict(number=match.period, total=profile.periods if profile else 1,
                intermission=match.intermission, code=code, period_labels=period_labels,
                label_en=labels['en'], labels=labels)


# Bezeichnung der Officials, wenn das Profil keine eigene Funktion `referee` festlegt.
REFEREE_LABELS = {"de": "Schiedsrichter", "en": "Referee", "cs": "Rozhodčí"}


def public_profile(state):
    """Effektives Profil für öffentliche Antworten: aufgelöste Texte, nur öffentliche Felder."""
    if state.event is None:
        return None
    settings = state.event.sport_profile or SportProfile()
    vocabulary = display_profile(settings)
    for labels in vocabulary['translations'].values():
        if settings.score_mode != 'none':
            labels['score_label'] = labels['score_label'] or state.event.score_label
    public_ids = {field.id for field in settings.fields if public_field(field)}
    vocabulary['fields'] = [field for field in vocabulary['fields'] if field['id'] in public_ids]
    return vocabulary


def full_years(born, day):
    return day.year - born.year - ((day.month, day.day) < (born.month, born.day))


def public_field(field):
    return field.public and (field.target, field.id) not in {
        ('participant', 'birth_date'), ('participant', 'birth_year'), ('match', 'time_status'),
    }


def field_values(state, values, target):
    """Öffentliche Werte eines Ziels in Definitionsreihenfolge; fehlende Werte fehlen auch hier."""
    profile = state.event.sport_profile if state.event else None
    result = {}
    for definition in profile.fields if profile else ():
        if definition.target != target or not public_field(definition):
            continue
        if definition.type == 'age':
            born = values.get(definition.source)
            if born:
                result[definition.id] = full_years(date.fromisoformat(born), state.event.date_from)
        elif definition.id in values:
            result[definition.id] = values[definition.id]
    return result


def participant_values(state, match, participant_id):
    participant = next(p for p in state.participants if p.id == participant_id)
    fields = field_values(state, participant.fields, 'participant')
    record_defined = any(field.id == 'record' and field.target == 'participant'
                         and field.type == 'text' and field.public
                         for field in state.event.sport_profile.fields) if state.event.sport_profile else False
    if record_defined and any(isinstance(participant.fields.get(key), int) for key in BOUT_COUNTS):
        fields.pop('record', None)
        if all(isinstance(fields.get(key), int) for key in BOUT_COUNTS) and not bout_total_mismatch(fields):
            fields['record'] = '-'.join(str(fields[key]) for key in BOUT_COUNTS[1:])
    return {**fields,
            **field_values(state, match.participant_fields.get(participant_id, {}), 'match_participant')}


def officials_view(state, match, settings):
    if not settings.show_officials:
        return None
    referees = {referee.id: referee for referee in state.referees}
    roles = {role.id: role for role in settings.official_roles}
    result = []
    # Officials sind im Modell Einträge der Referee-Liste; position = Reihenfolge im Spiel.
    for index, referee_id in enumerate(match.officials, start=1):
        role = match.official_roles.get(referee_id, "referee")
        labels = dict(roles[role].labels) if role in roles else dict(REFEREE_LABELS)
        result.append(dict(referees[referee_id].model_dump(), position=index, role=role,
                           role_label_en=labels["en"], role_labels=labels))
    return result


def result_view(state, match):
    result = match.result
    if match.status != "finished" or result is None:
        return None
    methods = {method.id: method for method in state.event.sport_profile.result_methods} if state.event.sport_profile else {}
    view = dict(winner_id=result.winner_id,
                method=dict(id=result.method, labels=dict(methods[result.method].labels)) if result.method else None,
                end_period=result.end_period)
    if result.end_time is not None:
        view["end_time"] = result.end_time
    if result.votes:
        view["votes"] = dict(result.votes)
    return view


def schedule_participant(state, match, settings, slot):
    pid = getattr(match, slot)
    if pid is None:
        return None
    participant = next(p for p in state.participants if p.id == pid)
    confirmed = match.status != "scheduled"
    role = settings.roles.get(slot)
    return dict(id=pid, name=participant.name, short_name=participant.short_name,
                country_code=participant.country_code, club=participant.club,
                role=dict(id=role.id, labels=role.labels) if role else None,
                score=match.scores.get(pid) if confirmed and settings.score_mode != 'none' else None,
                sets_won=match.sets_won.get(pid) if confirmed and settings.sets_enabled else None,
                fields=participant_values(state, match, pid))


def public_event(event):
    if event is None:
        return None
    result = event.model_dump(mode="json", include={
        "name", "location", "date_from", "date_to", "logo_path", "organizer_logo_path",
        "organizer", "sport", "start_time", "timezone",
    })
    if not event.sport and event.sport_profile and event.sport_profile.sport != "generic":
        result["sport"] = event.sport_profile.sport
    return result


def schedule_view(state):
    """Öffentlicher Spielplan aller Sportarten; erst nach Freigabe mit Spielen."""
    event = state.event
    result = dict(revision=state.revision, published=bool(event and event.schedule_published), event=public_event(event),
                  timezone=event.timezone if event else None, sport_profile=public_profile(state), matches=[])
    if not result["published"]:
        return result
    settings = event.sport_profile or SportProfile()
    areas = {area.id: area for area in state.play_areas}
    for match in sorted(state.matches, key=lambda m: (m.order is None, m.order or 0, m.date, m.time, m.id)):
        result["matches"].append(dict(
            id=match.id, order=match.order, date=match.date.isoformat(), time=match.time.isoformat(),
            play_area=areas[match.play_area_id].model_dump(),
            stage=term(match.stage, match.stage_label) if settings.show_details else None,
            round=term(match.round, match.round_label) if settings.show_details else None,
            status="live" if match.status == "paused" else match.status,
            current=match.id == state.active_match_id,
            participant_1=schedule_participant(state, match, settings, "participant_1"),
            participant_2=schedule_participant(state, match, settings, "participant_2"),
            placeholder_1="" if match.participant_1 else match.placeholder_1,
            placeholder_2="" if match.participant_2 else match.placeholder_2,
            fields=field_values(state, match.fields, 'match'),
            officials=officials_view(state, match, settings),
            result=result_view(state, match)))
        if match.fields.get('time_status') == 'event_start_placeholder':
            result['matches'][-1]['time_confirmed'] = False
    return result


def live_view(state):
    match = current_match(state)
    profile = state.event.sport_profile if state.event else None
    settings = profile or SportProfile()
    vocabulary = public_profile(state)
    result = dict(status="idle", revision=state.revision, event=public_event(state.event),
                  match_id=None, order=None, fields=None, result=None,
                  play_area=None, left=None, right=None, officials=[] if settings.show_officials else None, period=None,
                  period_info=None, stage=None, round=None, sport_profile=vocabulary,
                  pairing_confirmed=False,
                  display=dict(score=settings.score_mode != "none", score_mode=settings.score_mode,
                               sets=settings.sets_enabled, counters=[c.id for c in settings.counters if c.enabled],
                               details=settings.show_details, officials=settings.show_officials) if state.event else None)
    if match is None:
        return result
    # Legacy paused states remain editable; the live contract describes an ongoing match.
    result.update(status="live" if match.status == "paused" else match.status, match_id=match.id, period=match.period,
                  play_area=next(a.model_dump() for a in state.play_areas if a.id == match.play_area_id),
                  period_info=period_info(match, profile),
                  stage=term(match.stage, match.stage_label) if settings.show_details else None,
                  round=term(match.round, match.round_label) if settings.show_details else None,
                  pairing_confirmed=match.side_l is not None and match.side_r is not None)
    result.update(order=match.order, fields=field_values(state, match.fields, 'match'),
                  result=result_view(state, match), officials=officials_view(state, match, settings))
    for key, pid in (("left", match.side_l), ("right", match.side_r)):
        if pid:
            participant = next(p for p in state.participants if p.id == pid)
            definitions = [c for c in settings.counters if c.enabled]
            counters = {d.id: counter_value(match, d, pid) for d in definitions}
            result[key] = dict(id=pid, name=participant.name, short_name=participant.short_name,
                               country_code=participant.country_code, club=participant.club,
                               score=match.scores[pid] if settings.score_mode != 'none' else None,
                               counters=counters,
                               counter_states={d.id: counter_level(d, counters[d.id]) for d in definitions},
                               sets_won=match.sets_won.get(pid) if settings.sets_enabled else None,
                               period_scores=({p: values[pid] for p, values in match.period_scores.items()}
                                              if settings.score_mode == 'period' else None),
                               role=next((dict(id=definition.id, labels=definition.labels) for role, definition in settings.roles.items()
                                          if getattr(match, role) == pid), None),
                               fields=participant_values(state, match, pid))
    return result


def snapshot(state):
    data = state.model_dump(mode="json", exclude={"events"})
    data["live"] = live_view(state)
    match = current_match(state)
    data["can_undo"] = bool(match and match.status in ("live", "paused") and any(
        not e.undone for e in state.point_events(match.id)))
    return data


def running_match(state):
    """Das vorbereitete oder laufende Spiel; None, solange keines aktiv ist."""
    match = current_match(state)
    return match if match and match.status in ("ready", "live", "paused") else None


def change_profile(state, profile):
    old = state.event.sport_profile
    if structure(old) != structure(profile):
        if any(m.status != 'scheduled' for m in state.matches):
            raise Conflict('Erfassungsstruktur ist nach Vorbereitung oder Spielbeginn festgelegt. Bezeichnungen und Anzeigeoptionen bleiben bearbeitbar.')
        # Only unstarted matches: replace empty initialized histories, never real results.
        if any(value for m in state.matches for values in m.counters.values()
               for history in values.values() for value in history.values()):
            raise Conflict('Vorhandene Counterwerte dürfen durch Profiländerungen nicht verloren gehen.')
        for match in state.matches:
            match.counters = {}
            match.period_scores = {}
            match.sets_won = {}
            initialize_period(match, profile)
    state.event.sport_profile = profile


def store(state, kind, data):
    """Einen Konfigurationseintrag speichern; gemeinsamer Weg für Formulare und CSV-Import.

    Während ein Spiel vorbereitet ist oder läuft, bleiben Veranstaltung, Play Areas sowie
    Teilnehmer und Officials dieses Spiels gesperrt; alles andere bleibt bearbeitbar."""
    running = running_match(state)
    if running and kind in ("event", "play-areas"):
        raise Conflict("Konfiguration ist während eines vorbereiteten oder laufenden Spiels gesperrt.")
    if kind == "event":
        item = Event.model_validate(data)
        if state.event:
            if "sport_profile" not in item.model_fields_set:
                item.sport_profile = state.event.sport_profile
            # Ältere Clients lassen die neueren optionalen Angaben weg.
            for key in ("schedule_published", "timezone", "sport", "organizer", "start_time",
                        "logo_path", "organizer_logo_path"):
                if key not in item.model_fields_set:
                    setattr(item, key, getattr(state.event, key))
            change_profile(state, item.sport_profile)
        state.event = item
        return
    model, key = {"play-areas": (PlayArea, "play_areas"),
                  "participants": (Participant, "participants"),
                  "referees": (Referee, "referees"),
                  "matches": (MatchPlan, "matches")}[kind]
    item = model.model_validate(data)
    if running and kind == "participants" and item.id in (running.participant_1, running.participant_2):
        raise Conflict("Teilnehmer des vorbereiteten oder laufenden Spiels sind bis zum Spielende gesperrt.")
    if running and kind == "referees" and item.id in running.officials:
        raise Conflict("Officials des vorbereiteten oder laufenden Spiels sind bis zum Spielende gesperrt.")
    collection = getattr(state, key)
    old = next((i for i in collection if i.id == item.id), None)
    if kind == "participants" and old:
        for key in ("country_code", "club", "fields"):
            if key not in item.model_fields_set:
                setattr(item, key, getattr(old, key))
    if kind == "matches":
        if not old and any(event.type == "match_removed" and event.match_id == item.id for event in state.events):
            raise Conflict("Die ID eines entfernten Spiels kann nicht wiederverwendet werden.")
        if old and old.status != "scheduled":
            raise Conflict("Nur geplante Spiele können bearbeitet werden.")
        if old and "officials" not in item.model_fields_set:
            item.officials = list(old.officials)
        # Ältere Clients kennen diese Felder nicht und dürfen sie nicht löschen.
        submitted = set(item.model_fields_set)
        for key in ("stage", "stage_label", "round_label", "order", "fields",
                    "participant_fields", "official_roles"):
            if old and key not in submitted:
                setattr(item, key, getattr(old, key))
        if "official_roles" not in submitted:
            # Funktionen entfernter Officials entfallen mit ihnen.
            item.official_roles = {k: v for k, v in item.official_roles.items() if k in item.officials}
        item = Match(**item.model_dump())
        if old:
            # Never reuse a control token after resetting/editing the same match.
            item.control_revision = old.control_revision
        initialize_period(item, state.event.sport_profile if state.event else None)
    if old:
        collection[collection.index(old)] = item
    else:
        collection.append(item)


async def persist(write, *args):
    """Schreibvorgang auch bei Request-Abbruch abschließen, bevor das Lock frei wird."""
    task = asyncio.create_task(asyncio.to_thread(write, *args))
    try:
        await asyncio.shield(task)
        return False
    except asyncio.CancelledError:
        await task
        return True


class Service:
    def __init__(self, path, state=None):
        self.path = path
        self.state = storage.load(path) if state is None else state
        self.lock = asyncio.Lock()
        self.subscribers = set()

    def subscribe(self):
        # All queue access runs on the ASGI loop, without intervening awaits.
        queue = asyncio.Queue(maxsize=1)
        self.subscribers.add(queue)
        queue.put_nowait(self.view())
        return queue

    def view(self):
        result = snapshot(self.state)
        result['live'] = self.live()
        result['bout_record_warnings'] = [p.id for p in self.state.participants if bout_total_mismatch(p.fields)]
        return result

    def live(self):
        return live_view(self.state)

    def schedule(self):
        return schedule_view(self.state)

    def check_context(self, command):
        """Der Veranstaltungskatalog ergänzt die Prüfung der aktiven Auswahl."""

    def changed(self):
        data = self.view()
        for queue in self.subscribers:
            if queue.full():
                queue.get_nowait()
            queue.put_nowait(data)
        return data

    async def apply(self, operation, command):
        payload = command.model_dump(mode="json")
        signature = hashlib.sha256(json.dumps([operation, payload], sort_keys=True).encode()).hexdigest()
        async with self.lock:
            self.check_context(command)
            previous = next((e for e in self.state.events if e.request_id == str(command.request_id)), None)
            if previous:
                if previous.signature != signature:
                    raise Conflict("Request-ID wurde bereits für eine andere Aktion verwendet.")
                return self.view()
            if operation not in ("score", "counter", "sets") and command.expected_revision != self.state.revision:
                raise Conflict("Zustand wurde inzwischen geändert. Bitte Anzeige prüfen und erneut bedienen.")
            candidate = self.state.model_copy(deep=True)
            event_data = self.mutate(candidate, operation, command)
            candidate.revision += 1
            candidate.events.append(ActionEvent(
                id=str(uuid4()), type=event_data.pop("type", operation),
                timestamp=datetime.now(timezone.utc), revision=candidate.revision,
                request_id=str(command.request_id), signature=signature, **event_data))
            candidate = State.model_validate(candidate.model_dump())
            cancelled = await persist(storage.save, self.path, candidate)
            self.state = candidate
            data = self.changed()
            if cancelled:
                raise asyncio.CancelledError
            return data

    def mutate(self, state, operation, command):
        match = current_match(state)
        if operation == "remove-match":
            selected = next((m for m in state.matches if m.id == command.match_id), None)
            if selected is None or selected.status != "scheduled":
                raise Conflict("Nur geplante Spiele können entfernt werden.")
            if state.active_match_id == selected.id:
                state.active_match_id = None
            state.matches.remove(selected)
            return {"type": "match_removed", "match_id": selected.id}
        if operation.startswith("config/"):
            if operation == 'config/sport-profile':
                if state.event is None:
                    raise Conflict('Keine Veranstaltung ausgewählt.')
                if set(command.data) != {'sport_profile'}:
                    raise ValueError('invalid_input')
                profile = SportProfile.model_validate(command.data['sport_profile']) if command.data['sport_profile'] is not None else None
                change_profile(state, profile)
                return {'type': 'configuration_changed'}
            store(state, operation.split("/")[1], command.data)
            return {"type": "configuration_changed"}
        if operation in ("select", "start-planned"):
            if match and match.status in ("ready", "live", "paused"):
                raise Conflict("Aktuelles Spiel zuerst beenden oder Vorbereitung zurücknehmen.")
            selected = next((m for m in state.matches if m.id == command.match_id), None)
            # Beendete Spiele dürfen erneut ausgewählt werden, um sie mit `reopen` fortzuführen.
            if operation == "select" and (selected is None or selected.status not in ("scheduled", "finished")):
                raise Conflict("Bitte ein geplantes oder beendetes Spiel auswählen.")
            if operation == "start-planned":
                if (selected is None or selected.status != "scheduled"
                        or selected.participant_1 is None or selected.participant_2 is None):
                    raise Conflict("Zum Starten braucht das geplante Spiel zwei bestätigte Teilnehmer.")
                first, second = selected.participant_1, selected.participant_2
                prepare_match(selected, state.event.sport_profile, first, second, first, second)
                selected.status = "live"
                selected.control_revision += 1
            state.active_match_id = selected.id
            return {"type": "match_started" if operation == "start-planned" else "match_selected", "match_id": selected.id}
        if match is None or command.match_id != match.id:
            raise Conflict("Das angezeigte Spiel ist nicht mehr ausgewählt.")
        allowed = {
            "prepare": {"scheduled", "ready"}, "unprepare": {"ready"},
            "start": {"ready"}, "score": {"live", "paused"},
            "sets": {"live", "paused"},
            "counter": {"live", "paused"}, "period": {"live", "paused"},
            "intermission": {"live", "paused"},
            "switch-sides": {"ready", "live", "paused"},
            "undo": {"live", "paused"}, "finish": {"live", "paused"},
            "reopen": {"finished"}, "result": {"finished"},
            "reset": {"ready", "live", "paused", "finished"},
        }
        if match.status not in allowed[operation]:
            raise Conflict("Diese Aktion ist im aktuellen Spielzustand nicht erlaubt.")
        event = {"match_id": match.id}
        if operation == "prepare":
            prepare_match(match, state.event.sport_profile, command.participant_1, command.participant_2,
                          command.side_l, command.side_r)
        elif operation in ("unprepare", "reset"):
            match.status = "scheduled"
            match.result = None
            match.side_l = match.side_r = None
            match.scores = {}
            match.counters = {}
            match.period_scores = {}
            match.sets_won = {}
            match.period = 1
            match.intermission = False
            if operation == "reset":
                event["type"] = "match_reset"
        elif operation == "start":
            match.status = "live"
            event["type"] = "match_started"
        elif operation in ("score", "sets"):
            if command.control_revision != match.control_revision:
                raise Conflict("Spielzustand oder Seiten wurden geändert. Bitte Anzeige prüfen.")
            pid = match.side_l if command.side == "L" else match.side_r
            if command.participant_id != pid:
                raise Conflict("Teilnehmer steht nicht mehr auf dieser Seite.")
            profile = state.event.sport_profile or SportProfile()
            if operation == "score" and (profile.score_mode == "none" or abs(command.delta) not in profile.score_steps):
                raise ValueError("invalid_input")
            if operation == "sets" and not profile.sets_enabled:
                raise Conflict("Satzerfassung ist im Sportprofil deaktiviert.")
            if operation == "sets" and not match.sets_won:
                match.sets_won = {participant: 0 for participant in match.scores}
            scores = match.sets_won if operation == "sets" else match.scores
            if scores[pid] + command.delta < 0:
                raise Conflict("Score darf nicht negativ werden.")
            scores[pid] += command.delta
            if operation == "score" and profile.score_mode == "period":
                match.period_scores[str(match.period)] = dict(match.scores)
                event['period'] = match.period
            event.update(participant_id=pid, delta=command.delta)
        elif operation == "counter":
            if command.control_revision != match.control_revision or command.period != match.period:
                raise Conflict("Spielzustand, Seiten oder Abschnitt wurden geändert. Bitte Anzeige prüfen.")
            profile = state.event.sport_profile
            definition = next((c for c in profile.counters if c.id == command.counter_id), None) if profile else None
            if definition is None or not definition.enabled or command.participant_id not in match.scores:
                raise Conflict("Unbekannter Counter oder Teilnehmer dieses Spiels.")
            value = counter_value(match, definition, command.participant_id) + command.delta
            if value < 0:
                raise Conflict("Counter darf nicht negativ werden.")
            match.counters.setdefault(definition.id, {}).setdefault(command.participant_id, {})[str(match.period)] = value
            event.update(participant_id=command.participant_id, counter_id=definition.id,
                         period=match.period, delta=command.delta)
        elif operation == "period":
            profile = state.event.sport_profile
            if not profile or command.period != match.period + 1 or command.period > profile.periods:
                raise Conflict("Nur der nächste konfigurierte Abschnitt kann gestartet werden.")
            initialize_period(match, profile)
            for definition in profile.counters:
                for pid in match.scores:
                    value = 0 if definition.reset_each_period else counter_value(match, definition, pid)
                    match.counters[definition.id][pid][str(command.period)] = value
            match.period = command.period
            if profile.score_mode == "period":
                match.scores = {pid: 0 for pid in match.scores}
                match.period_scores[str(match.period)] = dict(match.scores)
            match.intermission = False
            event.update(type="period_changed", period=match.period)
        elif operation == "intermission":
            profile = state.event.sport_profile
            if command.intermission == match.intermission:
                raise Conflict("Pause zwischen Abschnitten ist bereits so gesetzt.")
            if command.intermission and (not profile or match.period >= profile.periods):
                raise Conflict("Pause zwischen Abschnitten nur vor dem letzten Abschnitt.")
            match.intermission = command.intermission
            event.update(type="intermission_started" if match.intermission else "intermission_ended",
                         period=match.period)
        elif operation == "switch-sides":
            match.side_l, match.side_r = match.side_r, match.side_l
            event["type"] = "side_switch"
        elif operation == "undo":
            last = next((e for e in state.point_events(match.id) if not e.undone), None)
            if last is None:
                raise Conflict("Keine Punkte- oder Satzaktion zum Zurücknehmen vorhanden.")
            if last.type == "sets":
                match.sets_won[last.participant_id] -= last.delta
            elif state.event.sport_profile and state.event.sport_profile.score_mode == "period":
                match.period_scores[str(last.period)][last.participant_id] -= last.delta
                match.scores = dict(match.period_scores[str(match.period)])
            else:
                match.scores[last.participant_id] -= last.delta
            last.undone = True
            event.update(participant_id=last.participant_id, delta=-last.delta, undo_of=last.id, period=last.period)
        elif operation == "finish":
            match.status = "finished"
            match.intermission = False
            # Das bestätigte Ergebnis kann gleich mit dem Spielende übernommen werden.
            match.result = MatchResult.model_validate(command.result.model_dump()) if getattr(command, "result", None) else None
            event["type"] = "match_finished"
        elif operation == "result":
            # Ergebnis eines beendeten Spiels bestätigen oder korrigieren; null entfernt es.
            match.result = MatchResult.model_validate(command.result.model_dump()) if command.result else None
            event["type"] = "result_changed"
        elif operation == "reopen":
            # Wiederöffnen erhält die Wettkampfdaten und benötigt keinen weiteren Resume-Schritt.
            # Das Ergebnis wird beim erneuten Beenden wieder bestätigt.
            match.status = "live"
            match.result = None
            event["type"] = "match_reopened"
        if operation not in ("score", "counter", "sets"):
            match.control_revision += 1
        return event
