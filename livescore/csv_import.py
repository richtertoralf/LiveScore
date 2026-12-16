"""CSV-Listen für Veranstaltung, Teilnehmer und Spielplan (#33): Vorlage, Prüfung mit Zeilenangaben, Übernahme.

Feste Spalten je Liste; die Profilfelder der Veranstaltung kommen als weitere Spalten hinzu.
Eine fehlende Spalte lässt vorhandene Werte unverändert, eine leere Zelle setzt den
Standardwert. Ein Import gilt ganz oder gar nicht und löscht nichts. Gespeichert wird über
denselben Weg wie in den Konfigurationsformularen.
"""
from contextlib import contextmanager
import csv
from datetime import date
import hashlib
import io
import json
import re
import unicodedata

from pydantic import TypeAdapter, ValidationError

from .models import BOUT_COUNTS, BOUT_COUNT_ERROR, BOUT_TOTAL_WARNING, Event, ID, MatchPlan, Participant, State, bout_total_mismatch
from .service import Conflict, store

KINDS = ('event', 'participants', 'matches')
BASE = {
    'event': ('name', 'sport', 'organizer', 'location', 'date_from', 'date_to', 'start_time',
              'timezone', 'logo_path', 'organizer_logo_path'),
    'participants': ('id', 'name', 'short_name', 'country_code', 'club', 'logo_path'),
    'matches': ('id', 'order', 'date', 'time', 'play_area', 'stage', 'stage_label', 'round', 'round_label',
                'participant_1', 'participant_2', 'placeholder_1', 'placeholder_2'),
}
# Pflichtwerte für neue Einträge; bei vorhandenen Einträgen darf die Spalte fehlen.
REQUIRED = {'participants': ('name',), 'matches': ('date', 'time', 'play_area')}
OFFICIAL = re.compile(r'^official(_role)?_([1-9][0-9]?)$')
NUMBER = re.compile(r'^-?[0-9]+(?:[.,][0-9]+)?$')
ISO_DATE = re.compile(r'^[0-9]{4}-[0-9]{2}-[0-9]{2}$')
GERMAN_DATE = re.compile(r'^([0-9]{1,2})\.([0-9]{1,2})\.([0-9]{4})$')
TIME = re.compile(r'^([0-9]{1,2}):([0-9]{2})(?::([0-9]{2}))?$')
MAX_ERRORS = 100
ids = TypeAdapter(ID)


class RowError(ValueError):
    def __init__(self, message, column=None, line=None):
        super().__init__(message)
        self.column, self.line = column, line


class CsvInvalid(ValueError):
    """Die Datei wird ganz abgelehnt; errors nennt Zeile, Spalte, Wert und Meldung."""
    def __init__(self, errors, detail='csv_invalid'):
        super().__init__(detail)
        self.errors = errors


def profile_fields(state, target):
    profile = state.event.sport_profile if state.event else None
    return [f for f in (profile.fields if profile else []) if f.target == target and f.type != 'age']


def official_roles(state):
    profile = state.event.sport_profile if state.event else None
    return profile.official_roles if profile else []


def field_columns(state, kind):
    """Profilspalten: Teilnehmerfelder bzw. Spielfelder und kampfbezogene Werte je Teilnehmer 1/2."""
    if kind == 'event':
        return []
    if kind == 'participants':
        return [(f.id, ('field', f)) for f in profile_fields(state, 'participant')]
    return [*((f.id, ('field', f)) for f in profile_fields(state, 'match')),
            *((f'{f.id}_{slot}', ('slot', f, slot)) for f in profile_fields(state, 'match_participant') for slot in (1, 2))]


def column_kind(state, kind, column):
    if column in BASE[kind]:
        return ('base', column)
    official = kind == 'matches' and OFFICIAL.match(column)
    if official:
        return ('role' if official[1] else 'official', int(official[2]))
    return dict(field_columns(state, kind)).get(column)


def columns(state, kind):
    """Spalten der Vorlage in fester Reihenfolge."""
    if kind == 'event':
        return BASE[kind]
    if kind == 'participants':
        return [*BASE[kind], *(name for name, _ in field_columns(state, kind))]
    count = max([1, *(len(m.officials) for m in state.matches)])
    roles = bool(official_roles(state))
    officials = [c for n in range(1, count + 1) for c in (f'official_{n}', *([f'official_role_{n}'] if roles else []))]
    return [*BASE[kind], *officials, *(name for name, _ in field_columns(state, kind))]


def text(value):
    if value is None:
        return ''
    if isinstance(value, float):
        return (str(int(value)) if value.is_integer() else repr(value)).replace('.', ',')
    return value.isoformat() if isinstance(value, date) else str(value)


def label(items, item_id, attribute):
    """Name statt ID, wenn er eindeutig zurückführt; sonst die ID."""
    item = next((i for i in items if i.id == item_id), None)
    if item is None:
        return item_id or ''
    name = getattr(item, attribute)
    unique = sum(getattr(i, attribute).casefold() == name.casefold() for i in items) == 1
    return name if unique and not any(i.id == name and i is not item for i in items) else item.id


def cell(state, kind, column, item):
    """Zellwert eines gespeicherten Eintrags, wie ihn Vorlage und Vorschau zeigen."""
    what = column_kind(state, kind, column)
    if what[0] == 'base':
        if column == 'play_area':
            return label(state.play_areas, item.play_area_id, 'label')
        if column in ('participant_1', 'participant_2'):
            return label(state.participants, getattr(item, column), 'name') if getattr(item, column) else ''
        if column == 'time':
            return item.time.strftime('%H:%M') if item.time.second == 0 else item.time.isoformat()
        return text(getattr(item, column))
    if what[0] in ('official', 'role'):
        referee = item.officials[what[1] - 1] if what[1] <= len(item.officials) else None
        if referee is None:
            return ''
        return label(state.referees, referee, 'name') if what[0] == 'official' else item.official_roles.get(referee, '')
    if what[0] == 'field':
        return text(item.fields.get(what[1].id))
    participant = getattr(item, f'participant_{what[2]}')
    return text(item.participant_fields.get(participant, {}).get(what[1].id)) if participant else ''


def template(state, kind):
    """Aktueller Stand als CSV: UTF-8 mit BOM und Semikolon, damit Excel die Datei direkt öffnet."""
    names = columns(state, kind)
    out = io.StringIO()
    writer = csv.writer(out, delimiter=';')
    writer.writerow(names)
    items = [state.event] if kind == 'event' else getattr(state, kind)
    for item in items:
        if item is None:
            continue
        writer.writerow([cell(state, kind, column, item) for column in names])
    return '\ufeff' + out.getvalue()


def parse_date(value):
    german = GERMAN_DATE.match(value)
    value = f'{german[3]}-{int(german[2]):02d}-{int(german[1]):02d}' if german else value
    try:
        if ISO_DATE.match(value):
            return date.fromisoformat(value).isoformat()
    except ValueError:
        pass
    raise RowError('Datum als JJJJ-MM-TT oder TT.MM.JJJJ angeben.')


def parse_time(value):
    match = TIME.match(value)
    if not match or int(match[1]) > 23 or int(match[2]) > 59 or int(match[3] or 0) > 59:
        raise RowError('Uhrzeit als HH:MM angeben.')
    return f'{int(match[1]):02d}:{match[2]}:{match[3] or "00"}'


def choice(options, value, message):
    wanted = value.casefold()
    for option in options:
        if value == option.id or wanted in {text.casefold() for text in option.labels.values()}:
            return option.id
    raise RowError(message)


def field_value(field, value):
    if field.type == 'number':
        if not NUMBER.match(value):
            raise RowError('Zahl erwartet, etwa 74,5 oder 74.5.')
        value = value.replace(',', '.')
        number = float(value) if '.' in value else int(value)
        if field.target == 'participant' and field.id in BOUT_COUNTS:
            if not isinstance(number, int) or number < 0:
                raise RowError(BOUT_COUNT_ERROR)
        return number
    if field.type == 'date':
        return parse_date(value)
    if field.type == 'choice':
        return choice(field.options, value, 'Wert ist keine Auswahl des Sportprofils.')
    if len(value) > 200:
        raise RowError('Text ist zu lang.')
    return value


def reference(items, value, attribute, missing):
    """ID oder eindeutiger Name (ohne Groß-/Kleinschreibung) eines vorhandenen Eintrags."""
    if any(i.id == value for i in items):
        return value
    found = [i for i in items if getattr(i, attribute).casefold() == value.casefold()]
    if len(found) == 1:
        return found[0].id
    raise RowError('Name ist mehrdeutig; ID verwenden.' if found else missing)


# Spielplanverweise, die bei einem neuen Namen angelegt werden: Konfigurationsart, Liste, Namensattribut, ID-Ersatz.
NAMED = {'play_area': ('play-areas', 'play_areas', 'label', 'play-area'),
         'official': ('referees', 'referees', 'name', 'official')}


def named(state, what, value):
    """ID oder eindeutiger Name einer Play Area bzw. eines Officials; ein neuer Name legt den Eintrag an.

    So richtet ein Spielplan auch eine Veranstaltung ein, der Play Areas und Officials noch fehlen.
    Die Vorschau nennt die neuen Einträge."""
    kind, key, attribute, fallback = NAMED[what]
    items = getattr(state, key)
    if any(i.id == value or getattr(i, attribute).casefold() == value.casefold() for i in items):
        return reference(items, value, attribute, '')
    if len(value) > 200:
        raise RowError('Text ist zu lang.')
    normalized = unicodedata.normalize('NFKD', value).encode('ascii', 'ignore').decode().lower()
    base = re.sub(r'[^a-z0-9]+', '-', normalized).strip('-')[:70].rstrip('-') or fallback
    item_id, number = base, 2
    while any(i.id == item_id for i in items):
        item_id, number = f'{base}-{number}', number + 1
    try:
        store(state, kind, {'id': item_id, attribute: value})
    except Conflict as error:
        raise RowError(str(error)) from None
    return item_id


def validation_error(error):
    first = error.errors()[0]
    loc = [str(part) for part in first['loc']]
    column = loc[1] if loc[:1] == ['fields'] and len(loc) > 1 else {'play_area_id': 'play_area'}.get(loc[0], loc[0]) if loc else None
    if first['type'] == 'value_error':
        message = first['msg'].removeprefix('Value error, ')
    elif first['type'] == 'string_too_long':
        message = 'Text ist zu lang.'
    elif column == 'country_code':
        message = 'Ländercode: zwei Buchstaben, etwa DE.'
    else:
        message = 'Ungültiger Wert.'
    return RowError(message, column)


@contextmanager
def column_errors(column):
    try:
        yield
    except RowError as error:
        error.column = error.column or column
        raise


def default(model, key):
    return model.model_fields[key].get_default(call_default_factory=True)


def participant_row(state, item_id, cells, columns):
    old = next((p for p in state.participants if p.id == item_id), None)
    data = old.model_dump(mode='json') if old else {'id': item_id}
    for column, what in columns.items():
        with column_errors(column):
            participant_cell(data, column, what, cells[column])
    if old is None and 'name' not in columns:
        raise RowError('Pflichtwert fehlt.', 'name')
    return old, data


def participant_cell(data, column, what, value):
    if what[0] == 'base' and column != 'id':
        if not value and column == 'name':
            raise RowError('Pflichtwert fehlt.')
        data[column] = (value.upper() if column == 'country_code' else value) or default(Participant, column)
    elif what[0] == 'field':
        data.setdefault('fields', {})
        if value:
            data['fields'][column] = field_value(what[1], value)
        else:
            data['fields'].pop(column, None)


def match_cell(state, data, column, value):
    key = 'play_area_id' if column == 'play_area' else column
    if not value:
        if column in REQUIRED['matches']:
            raise RowError('Pflichtwert fehlt.')
        data[key] = default(MatchPlan, key)
    elif column == 'date':
        data[key] = parse_date(value)
    elif column == 'time':
        data[key] = parse_time(value)
    elif column == 'order':
        if not value.isascii() or not value.isdigit() or int(value) < 1:
            raise RowError('Ganze Zahl ab 1 erwartet.')
        data[key] = int(value)
    elif column == 'play_area':
        data[key] = named(state, 'play_area', value)
    elif column in ('participant_1', 'participant_2'):
        data[key] = reference(state.participants, value, 'name', 'Teilnehmer nicht vorhanden; zuerst die Teilnehmerliste importieren.')
    else:
        data[key] = value


def match_row(state, item_id, cells, columns):
    old = next((m for m in state.matches if m.id == item_id), None)
    data = ({k: v for k, v in old.model_dump(mode='json').items() if k in MatchPlan.model_fields}
            if old else {'id': item_id})
    for column, what in columns.items():
        if what[0] == 'base' and column != 'id':
            with column_errors(column):
                match_cell(state, data, column, cells[column])
    if old is None:
        for column in REQUIRED['matches']:
            if column not in columns:
                raise RowError('Pflichtwert fehlt.', column)
    slots = sorted(what[1] for what in columns.values() if what[0] == 'official')
    if slots:
        # Official-Spalten beschreiben die Besetzung vollständig; fehlt die Funktionsspalte, bleibt die bisherige Funktion.
        previous, officials, roles = data.get('official_roles', {}), [], {}
        for slot in slots:
            value, role = cells[f'official_{slot}'], cells.get(f'official_role_{slot}', '')
            if not value:
                if role:
                    raise RowError('Funktion ohne Official.', f'official_role_{slot}')
                continue
            with column_errors(f'official_{slot}'):
                referee = named(state, 'official', value)
            officials.append(referee)
            if f'official_role_{slot}' not in columns:
                if referee in previous:
                    roles[referee] = previous[referee]
            elif role:
                with column_errors(f'official_role_{slot}'):
                    roles[referee] = choice(official_roles(state), role, 'Funktion ist im Sportprofil nicht vorgesehen.')
        data['officials'], data['official_roles'] = officials, roles
    for column, what in columns.items():
        if what[0] == 'field':
            data.setdefault('fields', {})
            if cells[column]:
                with column_errors(column):
                    data['fields'][what[1].id] = field_value(what[1], cells[column])
            else:
                data['fields'].pop(what[1].id, None)
    slot_columns = [(column, what[1], what[2]) for column, what in columns.items() if what[0] == 'slot']
    if slot_columns or 'participant_1' in columns or 'participant_2' in columns:
        # Kampfbezogene Werte gehören zum Teilnehmer der Paarung, nie zur Bildschirmseite.
        pair = {data.get('participant_1'), data.get('participant_2')} - {None}
        values = {pid: dict(v) for pid, v in data.get('participant_fields', {}).items() if pid in pair}
        for column, field, slot in slot_columns:
            participant = data.get(f'participant_{slot}')
            if not cells[column]:
                if participant:
                    values.get(participant, {}).pop(field.id, None)
                continue
            if not participant:
                raise RowError('Wert benötigt einen Teilnehmer an dieser Position.', column)
            with column_errors(column):
                values.setdefault(participant, {})[field.id] = field_value(field, cells[column])
        data['participant_fields'] = {pid: v for pid, v in values.items() if v}
    return old, data


def describe(state, kind, item):
    if kind == 'participants':
        return item.name
    names = [label(state.participants, p, 'name') if p else placeholder
             for p, placeholder in ((item.participant_1, item.placeholder_1), (item.participant_2, item.placeholder_2))]
    number = f'#{item.order} · ' if item.order else ''
    return f'{number}{item.date.isoformat()} {item.time.strftime("%H:%M")} · {names[0]} – {names[1]}'


def read(content):
    """Kopfzeile und Datenzeilen mit Zeilennummer; Trennzeichen Semikolon oder Komma laut Kopfzeile."""
    content = content.removeprefix('\ufeff')
    first = content.split('\n', 1)[0]
    reader = csv.reader(io.StringIO(content, newline=''), delimiter=';' if first.count(';') > first.count(',') else ',',
                        strict=True)
    records = []
    try:
        for row in reader:
            records.append((reader.line_num, row))
    except csv.Error:
        raise RowError('CSV-Format ungültig; Anführungszeichen prüfen.', line=reader.line_num) from None
    if not records or not any(value.strip() for value in records[0][1]):
        raise RowError('Datei ist leer oder ohne Kopfzeile.')
    return [value.strip() for value in records[0][1]], records[1:]


def event_row(state, cells, line, report):
    """Einzelne Zeile für das Anlageformular oder eine Korrektur der aktiven Veranstaltung."""
    old = state.event
    data = old.model_dump(mode='json', exclude={'sport_profile'}) if old else {}
    for column, value in cells.items():
        with column_errors(column):
            if column in ('name', 'date_from', 'date_to') and not value:
                raise RowError('Pflichtwert fehlt.')
            if column in ('date_from', 'date_to'):
                value = parse_date(value)
            if column == 'start_time' and value:
                clock = parse_time(value)
                if clock[-2:] != '00':
                    raise RowError('Uhrzeit als HH:MM angeben.')
                value = clock[:5]
            data[column] = value or default(Event, column)
    if old and data == old.model_dump(mode='json', exclude={'sport_profile'}):
        # Wie bei Teilnehmern und Spielen: Eine unveränderte Zeile stört auch ein laufendes Spiel nicht.
        report['unchanged'] += 1
        return
    if not old:
        for key in ('name', 'date_from'):
            if key not in data:
                raise RowError('Pflichtwert fehlt.', key)
        data.setdefault('date_to', data['date_from'])
    store(state, 'event', data)
    State.model_validate(state.model_dump())
    item = state.event
    entry = dict(line=line, id='event', label=item.name)
    if not old:
        report['created'].append(entry)
        report['event'] = item.model_dump(mode='json', include=set(BASE['event']))
    elif old == item:
        report['unchanged'] += 1
    else:
        entry['changes'] = [dict(column=key, old=text(getattr(old, key)), new=text(getattr(item, key)))
                            for key in cells if getattr(old, key) != getattr(item, key)]
        report['changed'].append(entry)


def new_report(kind):
    report = dict(kind=kind, created=[], changed=[], unchanged=0, errors=[], warnings=[])
    if kind == 'matches':
        report['play_areas'] = report['referees'] = []  # Namen, die der Spielplan neu anlegt
    return report


def add_error(report, line, error, value=None):
    if len(report['errors']) < MAX_ERRORS:
        report['errors'].append(dict(line=line, column=error.column, value=value, message=str(error)))


def apply(state, kind, content):
    """Prüft die Liste zeilenweise und übernimmt sie in state; Aufrufer verwerfen state bei Fehlern."""
    report = new_report(kind)
    try:
        header, records = read(content)
    except RowError as error:
        add_error(report, error.line or 1, error)
        header, records = [], []
    apply_rows(state, kind, header, records, report)
    report['preview_token'] = hashlib.sha256(json.dumps([content, report], sort_keys=True).encode()).hexdigest()
    return report


def apply_rows(state, kind, header, records, report):
    """Kopfzeile (Zeile 1) und Datenzeilen (Zeilennummer, Werte) prüfen und übernehmen; auch für XLSX."""
    def fail(line, error, value=None):
        add_error(report, line, error, value)

    known, areas, referees = {}, {a.id for a in state.play_areas}, {r.id for r in state.referees}
    for name, _ in field_columns(state, kind):
        if name in BASE[kind] or OFFICIAL.match(name):
            fail(1, RowError('Profilfeld hat denselben Namen wie eine Standardspalte.', name))
    for column in header:
        if not column:
            continue
        what = column_kind(state, kind, column)
        if column in known:
            fail(1, RowError('Spalte kommt mehrfach vor.', column))
        elif what is None:
            fail(1, RowError('Spalte ist unbekannt oder gehört nicht zum Sportprofil der Veranstaltung (Konfiguration → Sportprofil).', column))
        else:
            known[column] = what
    if kind != 'event' and header and 'id' not in known:
        fail(1, RowError('Spalte id fehlt.', 'id'))
    for column, what in known.items():
        if what[0] == 'role' and f'official_{what[1]}' not in known:
            fail(1, RowError('Spalte official_role_N benötigt die Spalte official_N.', column))
    seen = set()
    for line, row in records if not report['errors'] else ():
        values = [value.strip() for value in row]
        if not any(values):
            continue
        if any(values[len(header):]) or any(value and not header[i] for i, value in enumerate(values[:len(header)])):
            fail(line, RowError('Wert ohne Spaltenname; Zeile hat mehr Werte als die Kopfzeile.'))
            continue
        cells = {column: (values[i] if i < len(values) else '') for i, column in enumerate(header) if column}
        if kind == 'event':
            if seen:
                fail(line, RowError('Die Veranstaltungsdatei darf nur eine Datenzeile enthalten.'))
                break
            seen.add('event')
            try:
                event_row(state, cells, line, report)
            except (Conflict, ValueError) as error:
                if isinstance(error, ValidationError):
                    error = validation_error(error)
                elif not isinstance(error, RowError):
                    error = RowError(str(error))
                fail(line, error, cells.get(error.column))
            continue
        try:
            item_id = ids.validate_python(cells['id'])
        except ValidationError:
            fail(line, RowError('Ungültige ID: Buchstaben, Ziffern, - und _, höchstens 80 Zeichen.', 'id'), cells['id'])
            continue
        if item_id in seen:
            fail(line, RowError('ID kommt in der Datei mehrfach vor.', 'id'), item_id)
            continue
        seen.add(item_id)
        collection = getattr(state, kind)
        before = list(collection)
        try:
            old, data = (participant_row if kind == 'participants' else match_row)(state, item_id, cells, known)
            if old is not None and data == {k: v for k, v in old.model_dump(mode='json').items() if k in data}:
                report['unchanged'] += 1
                if kind == 'participants' and bout_total_mismatch(old.fields):
                    report['warnings'].append(dict(line=line, id=old.id, message=BOUT_TOTAL_WARNING))
                continue
            store(state, kind, data)
            item = next(i for i in collection if i.id == item_id)
            if kind == 'participants':
                if (old is None or old.name.casefold() != item.name.casefold()) and any(
                        p.name.casefold() == item.name.casefold() and p.id != item_id for p in collection):
                    raise RowError('Name ist bereits unter einer anderen ID vorhanden; ID aus der heruntergeladenen Liste verwenden.', 'name')
                State(event=state.event, participants=[item])
            else:
                State(event=state.event, play_areas=state.play_areas, participants=state.participants,
                      referees=state.referees, matches=[item])
        except (RowError, Conflict, ValueError) as error:
            collection[:] = before
            if isinstance(error, ValidationError):
                error = validation_error(error)
            elif not isinstance(error, RowError):
                error = RowError(str(error).removeprefix('Value error, '))
            fail(line, error, cells.get(error.column) if error.column else None)
            continue
        entry = dict(line=line, id=item_id, label=describe(state, kind, item))
        if kind == 'participants' and bout_total_mismatch(item.fields):
            report['warnings'].append(dict(line=line, id=item.id, message=BOUT_TOTAL_WARNING))
        if old is None:
            report['created'].append(entry)
        else:
            entry['changes'] = [dict(column=column, old=cell(state, kind, column, old), new=cell(state, kind, column, item))
                                for column in known if column != 'id'
                                and cell(state, kind, column, old) != cell(state, kind, column, item)]
            report['changed'].append(entry)
    if not report['errors'] and not seen:
        fail(1, RowError('Datei enthält keine Einträge.'))
    if kind == 'matches':
        report['play_areas'] = [a.label for a in state.play_areas if a.id not in areas]
        report['referees'] = [r.name for r in state.referees if r.id not in referees]
    return report
