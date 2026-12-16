"""XLSX-Arbeitsmappe für Veranstaltung, Teilnehmer und Spielplan (#65).

Zweites Lese- und Schreibformat für genau die Spalten der CSV-Listen. Jedes Datenblatt
wird in Kopfzeile und Datenzeilen übersetzt und mit der CSV-Prüfung übernommen; es gibt
kein eigenes Spaltenmodell und keine eigenen Fehlertexte. Das versteckte Blatt
„LiveScore“ ordnet die lesbaren Spaltentitel den technischen Spaltennamen zu und enthält
die Auswahllisten. Die Druckansicht besteht nur aus Formeln über die Datenblätter.
"""
import base64
import binascii
from datetime import date, datetime, time, timedelta
from decimal import Decimal
import hashlib
import io
import json
import re
import zipfile

from openpyxl import Workbook, load_workbook
from openpyxl.cell.cell import ILLEGAL_CHARACTERS_RE
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter, quote_sheetname
from openpyxl.worksheet.datavalidation import DataValidation

from . import csv_import
from .csv_import import KINDS, RowError

LANGUAGES = ('de', 'en', 'cs')
MEDIA_TYPE = 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'
# Grenzen gegen übergroße oder gepackte Dateien; eine Veranstaltung bleibt weit darunter.
MAX_BYTES = 2 * 1024 * 1024
MAX_UNPACKED = 20 * 1024 * 1024
MAX_ROWS = 5000
# openpyxl füllt jede Zeile bis zu ihrer letzten Zelle auf; eine Zelle in Spalte XFD wären 16384 Werte je Zeile.
MAX_COLUMNS = 1000
# Makros: VBA-Projekt, makrofähige Mappe, Excel-4-Makroblatt; nie ausgeführt, immer abgelehnt.
MACROS = re.compile(r'vbaproject|macroenabled|macrosheet', re.IGNORECASE)
# Leere Formelzeilen der Druckansicht und Mindestumfang von Auswahllisten und Textformat für ergänzte Zeilen.
SPARE_ROWS = 30
LIST_ROWS = 1000
KEYS = 'LiveScore'
INVALID = 'Ungültige LiveScore-Datei.'

# Texte der Oberfläche (static/i18n.js): deutscher Schlüssel → EN, CS; ein Test hält sie gleich.
UI = {
    'Veranstaltung': ('Event', 'Událost'),
    'Teilnehmer': ('Participants', 'Účastníci'),
    'Spielplan': ('Schedule', 'Rozpis'),
    'Name': ('Name', 'Název'),
    'Sportart': ('Sport', 'Sport'),
    'Veranstalter': ('Organizer', 'Pořadatel'),
    'Ort': ('Location', 'Místo'),
    'Datum von': ('Start date', 'Datum od'),
    'Datum bis': ('End date', 'Datum do'),
    'Veranstaltungsbeginn': ('Event start time', 'Začátek akce'),
    'Zeitzone (optional, z. B. Europe/Berlin)': ('Time zone (optional, e.g. Europe/Berlin)',
                                                 'Časové pásmo (volitelné, např. Europe/Prague)'),
    'Logo-Pfad': ('Logo path', 'Cesta k logu'),
    'Logo-Pfad des Veranstalters': ('Organizer logo path', 'Cesta k logu pořadatele'),
    'Kurzname': ('Short name', 'Zkrácený název'),
    'Ländercode (optional, z. B. DE)': ('Country code (optional, e.g. DE)', 'Kód země (volitelně, např. CZ)'),
    'Verein (optional)': ('Club (optional)', 'Oddíl (volitelné)'),
    'Kampf- bzw. Spielnummer (optional)': ('Bout or match number (optional)', 'Číslo zápasu (volitelné)'),
    'Datum': ('Date', 'Datum'),
    'Uhrzeit': ('Time', 'Čas'),
    'Play Area': ('Play area', 'Hrací plocha'),
    'Turnierphase (optional, z. B. Gruppenphase)': ('Tournament stage (optional, e.g. group stage)',
                                                    'Fáze turnaje (volitelné, např. skupinová fáze)'),
    'Turnierphase englisch (optional)': ('Tournament stage, English display (optional)',
                                         'Fáze turnaje – anglický text (volitelné)'),
    'Runde / Bezeichnung': ('Round / description', 'Kolo / popis'),
    'Runde englisch (optional)': ('Round, English display (optional)', 'Kolo – anglický text (volitelné)'),
    'Teilnehmer 1': ('Participant 1', 'Účastník 1'),
    'Teilnehmer 2': ('Participant 2', 'Účastník 2'),
    'Platzhalter 1': ('Placeholder 1', 'Zástupný text 1'),
    'Platzhalter 2': ('Placeholder 2', 'Zástupný text 2'),
    'Official': ('Official', 'Rozhodčí'),
    'Funktion': ('Role', 'Funkce'),
    'nicht öffentlich': ('not public', 'neveřejné'),
}
COLUMN_TEXT = {
    'name': 'Name', 'sport': 'Sportart', 'organizer': 'Veranstalter', 'location': 'Ort',
    'date_from': 'Datum von', 'date_to': 'Datum bis', 'start_time': 'Veranstaltungsbeginn',
    'timezone': 'Zeitzone (optional, z. B. Europe/Berlin)', 'logo_path': 'Logo-Pfad',
    'organizer_logo_path': 'Logo-Pfad des Veranstalters', 'short_name': 'Kurzname',
    'country_code': 'Ländercode (optional, z. B. DE)', 'club': 'Verein (optional)',
    'order': 'Kampf- bzw. Spielnummer (optional)', 'date': 'Datum', 'time': 'Uhrzeit', 'play_area': 'Play Area',
    'stage': 'Turnierphase (optional, z. B. Gruppenphase)', 'stage_label': 'Turnierphase englisch (optional)',
    'round': 'Runde / Bezeichnung', 'round_label': 'Runde englisch (optional)',
}
SHEET_TEXT = {'event': 'Veranstaltung', 'participants': 'Teilnehmer', 'matches': 'Spielplan'}
PRINT_TITLE = {'de': 'Druckansicht', 'en': 'Print view', 'cs': 'Tisková sestava'}
PRINT_TITLES = {title.casefold() for title in PRINT_TITLE.values()}
HEADER = dict(font=Font(bold=True), fill=PatternFill('solid', fgColor='DDDDDD'),
              alignment=Alignment(wrap_text=True, vertical='top'))


def ui(key, language):
    return key if language == 'de' else UI[key][LANGUAGES.index(language) - 1]


def short(text):
    """Spaltentitel ohne den erläuternden Klammerzusatz der Formularbeschriftung."""
    return re.sub(r'\s*\([^()]*\)$', '', text)


def sheet_title(kind, language):
    return ui(SHEET_TEXT[kind], language)


# Datenblätter werden in jeder Sprache und unter dem technischen Namen erkannt.
SHEET_KINDS = {name.casefold(): kind for kind in KINDS
               for name in (kind, *(sheet_title(kind, language) for language in LANGUAGES))}


def profile(state):
    return state.event.sport_profile if state.event else None


def slot_label(state, slot, language):
    role = profile(state).roles.get(f'participant_{slot}') if profile(state) else None
    return role.labels[language] if role else ui(f'Teilnehmer {slot}', language)


def titles(state, kind, names, language):
    """Lesbarer, im Blatt eindeutiger Spaltentitel je technischer Spalte."""
    result, used = {}, set()
    roles = bool(profile(state) and profile(state).roles)
    for name in names:
        what = csv_import.column_kind(state, kind, name)
        if what[0] == 'base':
            if name == 'id':
                text = 'ID'
            elif name in ('participant_1', 'participant_2'):
                text = slot_label(state, name[-1], language)
            elif name in ('placeholder_1', 'placeholder_2'):
                text = ui(f'Platzhalter {name[-1]}', language) + (f' · {slot_label(state, name[-1], language)}' if roles else '')
            else:
                text = short(ui(COLUMN_TEXT[name], language))
        elif what[0] in ('official', 'role'):
            text = f"{ui('Official' if what[0] == 'official' else 'Funktion', language)} {what[1]}"
        else:
            field = what[1]
            text = field.translations[language].label + (f' ({field.unit})' if field.unit else '')
            if not field.public:
                text += ' · ' + ui('nicht öffentlich', language)
            if what[0] == 'slot':
                text += ' · ' + slot_label(state, what[2], language)
        if text in used:
            text = f'{text} [{name}]'
        used.add(text)
        result[name] = text
    return result


def options(state, what):
    """Auswahlwerte einer Spalte: Profilfeld vom Typ choice oder Funktion der Officials."""
    if what[0] in ('field', 'slot') and what[1].type == 'choice':
        return what[1].options
    return csv_import.official_roles(state) if what[0] == 'role' else []


def option_label(items, value, language):
    """Bezeichnung in der Sprache, wenn sie beim Import eindeutig auf dieselbe ID zurückführt."""
    item = next((i for i in items if i.id == value), None)
    if item is None:
        return value
    try:
        return item.labels[language] if csv_import.choice(items, item.labels[language], '') == item.id else value
    except RowError:
        return value


def numeric(state, kind, name):
    what = csv_import.column_kind(state, kind, name)
    return name == 'order' if what[0] == 'base' else what[0] in ('field', 'slot') and what[1].type == 'number'


def cell_value(state, kind, name, item, language):
    """Wert der CSV-Vorlage; Zahlen als Zahl, Auswahlwerte mit ihrer Bezeichnung."""
    text = csv_import.cell(state, kind, name, item)
    if not text:
        return None
    if numeric(state, kind, name):
        value = float(text.replace(',', '.'))
        return int(value) if value.is_integer() and not re.search('[.,]', text) else value
    items = options(state, csv_import.column_kind(state, kind, name))
    return option_label(items, text, language) if items else text


def put(ws, row, column, value, text=True, style=None):
    cell = ws.cell(row, column)
    if isinstance(value, str):
        cell.value = ILLEGAL_CHARACTERS_RE.sub('', value)
        cell.data_type = 's'  # Freitext mit = + - @ wird nie zur Formel.
    else:
        cell.value = value
    if text:
        cell.number_format = '@'
    for key, setting in (style or {}).items():
        setattr(cell, key, setting)
    return cell


class Lists:
    """Auswahllisten auf dem versteckten Blatt, je Inhalt einmal."""
    def __init__(self, ws):
        self.ws, self.ranges, self.column = ws, {}, 5

    def range(self, key, values):
        if not values:
            return None
        if key not in self.ranges:
            put(self.ws, 1, self.column, key)
            for row, value in enumerate(values, 2):
                put(self.ws, row, self.column, value)
            letter = get_column_letter(self.column)
            self.ranges[key] = f'{quote_sheetname(KEYS)}!${letter}$2:${letter}${len(values) + 1}'
            self.column += 1
        return self.ranges[key]


def workbook(state, language='de', blank=False):
    """Arbeitsmappe der Veranstaltung; blank lässt Teilnehmer- und Spielzeilen weg."""
    book = Workbook()
    book.remove(book.active)
    sheets = {kind: book.create_sheet(sheet_title(kind, language)) for kind in KINDS}
    printed = book.create_sheet(PRINT_TITLE[language])
    keys = book.create_sheet(KEYS)
    keys.sheet_state = 'hidden'
    for column, text in enumerate(('kind', 'column', 'label'), 1):
        put(keys, 1, column, text)
    lists = Lists(keys)
    capacity = max(LIST_ROWS, len(state.participants) + 500, len(state.matches) + 500)
    layout = {}
    for kind, ws in sheets.items():
        names = list(csv_import.columns(state, kind))
        heading = titles(state, kind, names, language)
        items = [state.event] if kind == 'event' else [] if blank else getattr(state, kind)
        items = [item for item in items if item is not None]
        for index, name in enumerate(names, 1):
            put(ws, 1, index, heading[name], style=HEADER)
            put(keys, keys.max_row + 1, 1, kind)
            put(keys, keys.max_row, 2, name)
            put(keys, keys.max_row, 3, heading[name])
            values = [cell_value(state, kind, name, item, language) for item in items]
            text = not numeric(state, kind, name)
            for row, value in enumerate(values, 2):
                if value is not None:
                    put(ws, row, index, value, text)
            dimension = ws.column_dimensions[get_column_letter(index)]
            if text:
                dimension.number_format = '@'  # auch ergänzte Zeilen bleiben Text
            longest = max([len(str(v)) for v in values if v is not None] or [0])
            dimension.width = min(40, max(10, longest + 2, min(len(heading[name]), 24) + 2))
        ws.freeze_panes = 'A2'
        landscape(ws, '1:1')
        layout[kind] = dict(names=names, titles=heading,
                            letters={name: get_column_letter(i) for i, name in enumerate(names, 1)})
    validations(state, sheets, layout, lists, capacity, language)
    print_view(state, printed, sheets, layout, capacity, language)
    book.calculation.fullCalcOnLoad = True
    book.properties.creator = 'LiveScore'
    out = io.BytesIO()
    book.save(out)
    return out.getvalue()


def validations(state, sheets, layout, lists, capacity, language):
    """Auswahllisten: Teilnehmer aus dem Teilnehmerblatt, sonst vom versteckten Blatt."""
    letters = layout['participants']['letters']
    people = (f"{quote_sheetname(sheets['participants'].title)}!"
              f"${letters['name']}$2:${letters['name']}${capacity + 1}")
    for kind in ('participants', 'matches'):
        ws, rules = sheets[kind], {}
        for name in layout[kind]['names']:
            what = csv_import.column_kind(state, kind, name)
            if name in ('participant_1', 'participant_2'):
                source = people
            elif name == 'play_area':
                source = lists.range('play_areas', [csv_import.label(state.play_areas, a.id, 'label') for a in state.play_areas])
            elif what[0] == 'official':
                source = lists.range('referees', [csv_import.label(state.referees, r.id, 'name') for r in state.referees])
            elif options(state, what):
                key = 'official_roles' if what[0] == 'role' else 'field:' + what[1].id
                items = options(state, what)
                source = lists.range(key, [option_label(items, item.id, language) for item in items])
            else:
                continue
            if source:
                letter = layout[kind]['letters'][name]
                rules.setdefault(source, []).append(f'{letter}2:{letter}{capacity + 1}')
        for source, ranges in rules.items():
            rule = DataValidation(type='list', formula1=source, allow_blank=True,
                                  showErrorMessage=True, errorStyle='warning')
            for area in ranges:
                rule.add(area)
            ws.add_data_validation(rule)


def print_view(state, ws, sheets, layout, capacity, language):
    """Formeln über Spielplan und Teilnehmer; Excel und LibreOffice rechnen sie bei jeder Änderung neu."""
    event, people, plan = (quote_sheetname(sheets[kind].title) for kind in KINDS)
    ev = {name: f'{event}!${letter}$2' for name, letter in layout['event']['letters'].items()}
    p = layout['participants']['letters']
    m = layout['matches']['letters']
    heading = layout['matches']['titles']

    def area(name):
        return f'{people}!${p[name]}$2:${p[name]}${capacity + 1}'

    def column(name):
        return lambda row: f'{plan}!{m[name]}{row}&""'

    def name_of(slot):
        def formula(row):
            pid, placeholder = f'{plan}!{m[f"participant_{slot}"]}{row}', f'{plan}!{m[f"placeholder_{slot}"]}{row}'
            return (f'IF({pid}="",{placeholder}&"",IFERROR(INDEX({area("name")},MATCH({pid},{area("id")},0))&"",'
                    f'{pid}&""))')
        return formula

    def club_of(slot):
        def formula(row):
            pid = f'{plan}!{m[f"participant_{slot}"]}{row}'
            return (f'IF({pid}="","",IFERROR(INDEX({area("club")},MATCH({pid},{area("id")},0))&"",'
                    f'IFERROR(INDEX({area("club")},MATCH({pid},{area("name")},0))&"","")))')
        return formula

    settings = profile(state)
    # Spalten: Nummer, Zeit, ggf. Play Area und Turnierphase, beide Seiten mit Verein und
    # kampfbezogenen Werten, dann öffentliche Textfelder des Spiels.
    columns = [(heading[name], column(name), 12) for name in ('order', 'date', 'time')]
    if len(state.play_areas) > 1:
        columns.append((heading['play_area'], column('play_area'), 14))
    if settings is None or settings.show_details:
        columns += [(heading[name], column(name), 16) for name in ('stage', 'round')]
    fields = [f for f in csv_import.profile_fields(state, 'match_participant') if f.public]
    for slot in (1, 2):
        columns += [(heading[f'participant_{slot}'], name_of(slot), 24),
                    (short(ui('Verein (optional)', language)), club_of(slot), 20),
                    *((heading[f'{f.id}_{slot}'], column(f'{f.id}_{slot}'), 12) for f in fields)]
    columns += [(heading[f.id], column(f.id), 16) for f in csv_import.profile_fields(state, 'match')
                if f.public and f.type == 'text']
    ws['A1'] = f'={ev["name"]}&""'
    ws['A1'].font = Font(bold=True, size=14)
    ws['A2'] = (f'={ev["date_from"]}&IF(OR({ev["date_to"]}="",{ev["date_to"]}={ev["date_from"]}),"",'
                f'" – "&{ev["date_to"]})&IF({ev["location"]}="",""," · "&{ev["location"]})')
    rows = len(state.matches) + SPARE_ROWS
    for index, (title, formula, width) in enumerate(columns, 1):
        put(ws, 3, index, title, text=False, style=HEADER)
        ws.column_dimensions[get_column_letter(index)].width = max(width, *(len(word) + 2 for word in title.split()))
        for row in range(4, 4 + rows):
            source = row - 2  # Zeile 4 der Druckansicht zeigt Zeile 2 des Spielplans
            ws.cell(row, index).value = f'=IF({plan}!${m["id"]}{source}="","",{formula(source)})'
    ws.freeze_panes = 'A4'
    ws.print_area = f'A1:{get_column_letter(len(columns))}{3 + rows}'
    landscape(ws, '1:3')


def landscape(ws, titles):
    """A4 quer, eine Seite breit, Kopfzeilen auf jeder Seite."""
    ws.print_title_rows = titles
    ws.page_setup.orientation = 'landscape'
    ws.page_setup.paperSize = ws.PAPERSIZE_A4
    ws.page_setup.fitToWidth = 1
    ws.page_setup.fitToHeight = 0
    ws.sheet_properties.pageSetUpPr.fitToPage = True


def text_of(cell):
    """Zellwert als die Zeichenkette, die auch eine CSV-Datei liefern würde."""
    value = cell.value
    if value is None:
        return ''
    if isinstance(value, bool):
        # Wie JSON und schedule_published; die CSV-Listen haben keine eigene Ja/Nein-Schreibweise.
        return 'true' if value else 'false'
    if isinstance(value, datetime):
        # Reine Uhrzeiten liegen je nach Programm auf dem Excel-Nulltag, auch 00:00.
        if value.date() in (date(1899, 12, 30), date(1899, 12, 31), date(1900, 1, 1)):
            value = value.time()
        elif value.time() == time(0):
            return value.date().isoformat()
        else:
            return value.isoformat(sep=' ', timespec='minutes')
    if isinstance(value, date):
        return value.isoformat()
    if isinstance(value, timedelta) and timedelta(0) <= value < timedelta(days=1):
        value = (datetime.min + value).time()
    if isinstance(value, time):
        return value.strftime('%H:%M' if value.second == 0 else '%H:%M:%S')
    if isinstance(value, float) and value.is_integer():
        return str(int(value))
    if isinstance(value, float):
        text = repr(value)
        return format(Decimal(text), 'f') if 'e' in text else text
    return str(value).strip()


def rows_of(ws):
    """(Zeile, Werte, Spaltenpositionen mit Formeln) der nicht leeren Zeilen; Zeile 1 immer."""
    ws.reset_dimensions()
    result = []
    for number, row in enumerate(ws.iter_rows(), 1):
        # Vor der Umwandlung prüfen: Auch leere, nur formatierte Zellen zählen.
        if len(row) > MAX_COLUMNS or (number > MAX_ROWS and row):
            raise RowError(INVALID)
        values = [text_of(cell) for cell in row]
        if number == 1 or any(values):
            result.append((number, values, [i for i, cell in enumerate(row) if cell.data_type == 'f']))
    return result


def open_book(data):
    """Arbeitsmappe nur lesend öffnen; Makros und übergroße Inhalte vorher ablehnen."""
    try:
        with zipfile.ZipFile(io.BytesIO(data)) as archive:
            entries = archive.infolist()
            unpacked = sum(e.file_size for e in entries)
            names = archive.namelist()
            types = archive.read('[Content_Types].xml') if unpacked <= MAX_UNPACKED and '[Content_Types].xml' in names else b''
    except Exception:  # keine oder beschädigte ZIP-Datei
        raise RowError(INVALID) from None
    # Makros werden nie ausgeführt; erkannt an Dateiname oder Inhaltstyp, die Mappe wird abgelehnt.
    if unpacked > MAX_UNPACKED or MACROS.search(types.decode('utf-8', 'replace')) or any(map(MACROS.search, names)):
        raise RowError(INVALID)
    try:
        return load_workbook(io.BytesIO(data), read_only=True, data_only=False, keep_links=False)
    except Exception:  # beschädigte oder fremde Datei
        raise RowError(INVALID) from None


def ignored(book):
    """Namen der Blätter, die weder Liste noch Druckansicht noch das versteckte Blatt sind."""
    return [title for title in book.sheetnames if title != KEYS
            and title.strip().casefold() not in SHEET_KINDS.keys() | PRINT_TITLES]


def read(data):
    """Erkannte Datenblätter {kind: (Blattname, Zeilen)}, die Spaltenzuordnung des versteckten Blatts
    und die Namen der nicht gelesenen Blätter."""
    book = open_book(data)
    sheets, mapping = {}, {}
    try:
        for ws in book.worksheets:
            if ws.title == KEYS:
                for _, values, _ in rows_of(ws)[1:]:
                    kind, name, title = (values + ['', '', ''])[:3]
                    if kind in KINDS and name and title:
                        mapping.setdefault(kind, {})[title] = name
                continue
            kind = SHEET_KINDS.get(ws.title.strip().casefold())
            if kind is None:
                continue
            if kind in sheets:
                raise RowError(INVALID)
            sheets[kind] = (ws.title, rows_of(ws))
        return sheets, mapping, ignored(book)
    except RowError:
        raise
    except Exception:
        raise RowError(INVALID) from None
    finally:
        book.close()


def decode(content):
    try:
        data = base64.b64decode(content, validate=True)
    except (binascii.Error, ValueError):
        raise RowError(INVALID) from None
    if len(data) > MAX_BYTES:
        raise RowError('Datei ist größer als 2 MiB.')
    return data


def workbook_error(error):
    return dict(sheet=None, line=None, column=None, cell=None, value=None, message=str(error))


def participant_ids(names, ids, header, records):
    """Teilnehmerverweise im Spielplan, die vor der Übernahme genau einen Namen trafen, als ID.

    Der Spielplan nennt Teilnehmer meist beim Namen; so bleibt ein unveränderter Spielplan gültig, wenn das
    Teilnehmerblatt derselben Datei einen Namen berichtigt. IDs, Namen neuer Teilnehmer und mehrdeutige Namen bleiben."""
    result = []
    for line, values in records:
        values = list(values)
        for i, column in enumerate(header[:len(values)]):
            value = values[i].strip()
            if column in ('participant_1', 'participant_2') and value not in ids and len(names.get(value.casefold(), ())) == 1:
                values[i] = names[value.casefold()][0]
        result.append((line, values))
    return result


def parse(content):
    """Datei dekodieren und alle Blätter lesen: der aufwendige Teil eines Imports, ohne Bezug zum Zustand.

    Die Anwendung ruft ihn außerhalb des Event-Loops und vor dem Lock auf (#69), damit der Server während des
    Lesens weiter antwortet. Ergebnis: (Datenblätter, Spaltenzuordnung, nicht gelesene Blätter, Fehler oder None)."""
    try:
        return (*read(decode(content)), None)
    except RowError as error:
        return {}, {}, [], error


def apply(state, content, parsed=None):
    """Alle erkannten Blätter in der Reihenfolge Veranstaltung, Teilnehmer, Spielplan prüfen und in state übernehmen.

    parsed ist das Ergebnis von parse(content), sonst liest apply die Datei selbst.
    Aufrufer verwerfen state bei Fehlern; die Übernahme gilt ganz oder gar nicht."""
    report = dict(sheets=[], ignored_sheets=[], errors=[])
    sheets, mapping, report['ignored_sheets'], error = parse(content) if parsed is None else parsed
    if error is not None:
        report['errors'].append(workbook_error(error))
    # Namen vor der Übernahme, für Verweise des Spielplans auf umbenannte Teilnehmer
    names = {}
    for participant in state.participants:
        names.setdefault(participant.name.casefold(), []).append(participant.id)
    for kind in KINDS:
        if kind not in sheets:
            continue
        title, rows = sheets[kind]
        labels = mapping.get(kind, {})
        header = [labels.get(value, value) for value in (rows[0][1] if rows and rows[0][0] == 1 else [])]
        records, formulas = [], []
        for line, values, cells in rows:
            if line == 1:
                continue
            if cells:
                # Eine Formel hat je nach Programm keinen gespeicherten Wert; sie ist nie Teil der Daten.
                formulas += [(line, header[i] if i < len(header) and header[i] else None, values[i]) for i in cells]
            else:
                records.append((line, values))
        if not records and not formulas:
            continue  # leeres Blatt, etwa in der leeren Vorlage
        if kind == 'matches':
            records = participant_ids(names, {p.id for p in state.participants}, header, records)
        sheet = csv_import.new_report(kind)
        csv_import.apply_rows(state, kind, header, records, sheet)
        for line, column, value in formulas:
            csv_import.add_error(sheet, line, RowError('Ungültiger Wert.', column), value)
        sheet['errors'].sort(key=lambda error: error['line'])
        positions = {name: get_column_letter(i) for i, name in reversed(list(enumerate(header, 1))) if name}
        for error in sheet['errors']:
            letter = positions.get(error['column'])
            error.update(sheet=title, cell=f'{letter}{error["line"]}' if letter else None)
        report['sheets'].append(dict(sheet=title, **sheet))
    if not report['errors'] and not report['sheets']:
        report['errors'].append(workbook_error(RowError('Datei enthält keine Einträge.')))
    report['errors'] += [error for sheet in report['sheets'] for error in sheet['errors']]
    digest = hashlib.sha256(content.encode()).hexdigest()
    report['preview_token'] = hashlib.sha256(json.dumps([digest, report], sort_keys=True).encode()).hexdigest()
    return report
