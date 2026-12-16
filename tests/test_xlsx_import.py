"""XLSX-Arbeitsmappe (#65): Rundlauf, Vorlagen, Zelltypen, Fehlerorte, Schutz laufender Spiele und Rechte."""
import base64
from datetime import date, datetime, time, timedelta
import io
import json
from pathlib import Path
import re
import tempfile
import threading
from types import SimpleNamespace
import unittest
from unittest import mock
from uuid import uuid4
import zipfile

from fastapi.testclient import TestClient
from openpyxl import Workbook, load_workbook
from openpyxl.styles import Font
import yaml

from livescore import csv_import, xlsx_import
from livescore.app import create_app
from livescore.auth import AuthConfig, hash_password
from livescore.models import MatchPlan
from livescore.storage import load, save
from tests.test_csv_import import ARTIFACTS, BOXING, empty_event
from tools.xlsx_examples import EXAMPLES, TARGET, blind_football, boxing, showdown

ROOT = Path(__file__).resolve().parents[1]
INVALID = 'Ungültige LiveScore-Datei.'


def encode(data):
    return base64.b64encode(data).decode()


def book_of(data):
    return load_workbook(io.BytesIO(data))


def saved(book):
    out = io.BytesIO()
    book.save(out)
    return out.getvalue()


def cells(data):
    """Alle Zellwerte (Formeln als Text) und die Sichtbarkeit je Blatt."""
    return {ws.title: (ws.sheet_state, [[c.value for c in row] for row in ws.iter_rows()]) for ws in book_of(data).worksheets}


def comparable(state):
    """Veranstaltungsangaben der CSV-Spalten, Teilnehmer und Planungsdaten der Spiele."""
    event = {key: state['event'][key] for key in csv_import.BASE['event']}
    return event, state['participants'], [{k: v for k, v in m.items() if k in MatchPlan.model_fields} for m in state['matches']]


def emptied(state, **event):
    data = empty_event(state.model_dump(mode='json'))
    data['event'].update(event)
    return data


class XlsxTest(unittest.TestCase):
    def start(self, state, event_id='event'):
        temp = tempfile.TemporaryDirectory(dir=ARTIFACTS)
        self.addCleanup(temp.cleanup)
        directory = Path(temp.name)
        (directory / 'events').mkdir()
        data = state if isinstance(state, dict) else state.model_dump(mode='json')
        (directory / 'events' / f'{event_id}.json').write_text(json.dumps(data, ensure_ascii=False), encoding='utf-8')
        self.client = TestClient(create_app(auth_config=AuthConfig(enabled=False), data_dir=directory)).__enter__()
        client = self.client
        self.addCleanup(lambda: client.__exit__(None, None, None))
        current = self.state()
        self.client.post('/api/v1/event-catalog/select', json=dict(
            request_id=str(uuid4()), catalog_session=current['stream_id'],
            selection_token=current['selection_token'], event_id=event_id)).raise_for_status()

    def state(self):
        return self.client.get('/api/v1/tournament').json()

    def context(self):
        state = self.state()
        return dict(event_id=state['active_event_id'], selection_token=state['selection_token'])

    def request(self, operation, status=200, **fields):
        response = self.client.post('/api/v1/' + operation, json=dict(
            request_id=str(uuid4()), expected_revision=self.state()['revision'], **self.context(), **fields))
        self.assertEqual(response.status_code, status, response.text)
        return response.json()

    def download(self, language='de', blank=False):
        response = self.client.get('/api/v1/xlsx', params=dict(language=language, blank=str(blank).lower()))
        self.assertEqual(response.status_code, 200, response.text)
        self.assertEqual(response.headers['content-type'], xlsx_import.MEDIA_TYPE)
        return response.content

    def preview(self, data):
        content = data if isinstance(data, str) else encode(data)
        response = self.client.post('/api/v1/xlsx/preview', json=dict(self.context(), content=content))
        self.assertEqual(response.status_code, 200, response.text)
        return response.json()

    def load(self, data):
        report = self.preview(data)
        self.assertEqual(report['errors'], [])
        return report, self.request('xlsx', content=encode(data), preview_token=report['preview_token'])

    def errors(self, data):
        return [(e['sheet'], e['line'], e['column'], e['cell'], e['message']) for e in self.preview(data)['errors']]


class XlsxRoundTripTest(XlsxTest):
    def test_examples_round_trip_without_loss(self):
        for build, language in ((boxing, 'de'), (blind_football, 'cs'), (showdown, 'en')):
            with self.subTest(build.__name__):
                self.start(build())
                original = self.state()
                exported = self.download(language)
                # Andere Veranstaltungsangaben und ein anderer Zeitraum: Das Blatt Veranstaltung gilt vor dem Spielplan.
                self.start(emptied(build(), name='Platzhalter', location='', organizer='Alt', start_time=None,
                                   timezone=None, date_from='2030-01-01', date_to='2030-01-01'))
                report, state = self.load(exported)
                self.assertEqual([(s['kind'], len(s['created']), len(s['changed'])) for s in report['sheets']],
                                 [('event', 0, 1), ('participants', len(original['participants']), 0),
                                  ('matches', len(original['matches']), 0)])
                self.assertEqual(comparable(state), comparable(original))
                self.assertEqual(state['event']['sport_profile'], original['event']['sport_profile'])
                self.assertEqual(cells(self.download(language)), cells(exported))
                again = self.preview(exported)
                self.assertEqual([(s['unchanged'], s['created'], s['changed']) for s in again['sheets']],
                                 [(1, [], []), (len(original['participants']), [], []), (len(original['matches']), [], [])])

    def test_workbook_sets_up_event_that_has_only_its_sport_profile(self):
        """Ablauf ab „Neue Veranstaltung“: Profil gewählt, sonst leer; die Arbeitsmappe bringt Angaben, Play Areas, Listen."""
        for build, language in ((boxing, 'de'), (blind_football, 'cs'), (showdown, 'en')):
            with self.subTest(build.__name__):
                self.start(build())
                original, exported = self.state(), self.download(language)
                self.start(dict(event=dict(name='Neu', date_from='2030-01-01', date_to='2030-01-01',
                                           sport_profile=original['event']['sport_profile'])))
                report, state = self.load(exported)
                areas = {a['id']: a['label'] for a in original['play_areas']}
                used = sorted({areas[m['play_area_id']] for m in original['matches']})
                self.assertEqual([(s['kind'], len(s['created']), len(s['changed']), s.get('play_areas')) for s in report['sheets']],
                                 [('event', 0, 1, None), ('participants', len(original['participants']), 0, None),
                                  ('matches', len(original['matches']), 0, used)])
                self.assertEqual(sorted(a['label'] for a in state['play_areas']), used)
                # Gleich bis auf die IDs neu angelegter Play Areas und Officials, die aus dem Namen entstehen.
                def named(source, matches):
                    places = {a['id']: a['label'] for a in source['play_areas']}
                    people = {r['id']: r['name'] for r in source['referees']}
                    return [dict(m, play_area_id=places[m['play_area_id']], officials=[people[r] for r in m['officials']],
                                 official_roles={people[r]: role for r, role in m['official_roles'].items()}) for m in matches]
                event, participants, matches = comparable(state)
                expected_event, expected_participants, expected_matches = comparable(original)
                self.assertEqual((event, participants), (expected_event, expected_participants))
                self.assertEqual(named(state, matches), named(original, expected_matches))
                self.assertEqual(report['sheets'][2]['referees'],
                                 sorted({r['name'] for r in original['referees'] for m in original['matches']
                                         if r['id'] in m['officials']}, key=[r['name'] for r in original['referees']].index))
                self.assertEqual(self.preview(exported)['sheets'][2]['unchanged'], len(original['matches']))

    def test_stale_preview_and_retry(self):
        self.start(emptied(boxing()))
        data = xlsx_import.workbook(boxing())
        report = self.preview(data)
        self.request('config/participants', data=dict(id='alex-muster', name='Schon da'))
        self.assertEqual(self.request('xlsx', 409, content=encode(data), preview_token=report['preview_token'])['detail'],
                         'Import-Vorschau ist nicht mehr gültig. Datei erneut prüfen.')
        report, state = self.preview(data), self.state()
        body = dict(request_id=str(uuid4()), expected_revision=state['revision'], **self.context(),
                    content=encode(data), preview_token=report['preview_token'])
        first, retry = (self.client.post('/api/v1/xlsx', json=body) for _ in range(2))
        self.assertEqual((first.status_code, retry.status_code), (200, 200))
        self.assertEqual(retry.json()['revision'], state['revision'] + 1)
        self.assertEqual(len(self.state()['matches']), 3)

    def test_live_answers_while_a_workbook_is_read(self):
        # #69: Vorschau und Übernahme lesen die Mappe außerhalb des Event-Loops; die Live-Ausgabe wartet nicht darauf.
        self.start(emptied(boxing()))
        data = xlsx_import.workbook(boxing())
        original, started, release = xlsx_import.parse, threading.Event(), threading.Event()

        def slow(content):
            started.set(); release.wait(10)
            return original(content)

        def during_read(call):
            started.clear(); release.clear(); answers, live = [], []
            worker = threading.Thread(target=lambda: answers.append(call()))
            worker.start()
            self.assertTrue(started.wait(5))
            reader = threading.Thread(target=lambda: live.append(self.client.get('/api/v1/live').status_code))
            reader.start(); reader.join(5)
            answered = list(live)  # vor der Freigabe festhalten: Danach antwortet der Server ohnehin
            release.set(); worker.join(10); reader.join(10)
            self.assertEqual(answered, [200])
            return answers[0]

        with mock.patch.object(xlsx_import, 'parse', slow):
            report = during_read(lambda: self.preview(data))
            self.assertEqual(report['errors'], [])
            state = self.state()
            body = dict(request_id=str(uuid4()), expected_revision=state['revision'], **self.context(),
                        content=encode(data), preview_token=report['preview_token'])
            response = during_read(lambda: self.client.post('/api/v1/xlsx', json=body))
        self.assertEqual(response.status_code, 200, response.text)
        self.assertEqual((response.json()['revision'], response.json()['ignored_sheets']), (state['revision'] + 1, []))
        self.assertEqual(len(self.state()['matches']), 3)

    def test_committed_examples_are_generated_and_import_cleanly(self):
        for name, build, language in EXAMPLES:
            with self.subTest(name):
                data = (TARGET / name).read_bytes()
                self.assertEqual(cells(data), cells(xlsx_import.workbook(build(), language)))
                self.start(emptied(build()))
                report, state = self.load(data)
                self.assertEqual([len(s['created']) for s in report['sheets']],
                                 [0, len(build().participants), len(build().matches)])
        # Die Prag-Daten erscheinen nur mit synthetischen Referees.
        real = {r.name for r in load(ROOT / 'examples/prague-2026.json').referees}
        text = json.dumps(cells((TARGET / 'blindenfussball-beispiel.xlsx').read_bytes()), ensure_ascii=False)
        self.assertEqual({name for name in real if name in text}, set())
        self.assertIn('Referee A', text)


class XlsxLayoutTest(XlsxTest):
    def test_blank_templates_in_three_languages(self):
        self.start(BOXING)
        texts = {'de': ('Veranstaltung', 'Teilnehmer', 'Spielplan', 'Druckansicht', 'Rote Ecke', 'Gewichtsklasse'),
                 'en': ('Event', 'Participants', 'Schedule', 'Print view', 'Red corner', 'Weight category'),
                 'cs': ('Událost', 'Účastníci', 'Rozpis', 'Tisková sestava', 'Červený roh', 'Váhová kategorie')}
        for language, (event_title, people_title, plan_title, print_title, red, weight) in texts.items():
            with self.subTest(language):
                response = self.client.get('/api/v1/xlsx', params=dict(language=language, blank='true'))
                self.assertIn('attachment; filename="event-blank.xlsx"', response.headers['content-disposition'])
                book = book_of(response.content)
                self.assertEqual(book.sheetnames, [event_title, people_title, plan_title, print_title, 'LiveScore'])
                self.assertEqual(book['LiveScore'].sheet_state, 'hidden')
                event, people, plan, printed = book.worksheets[:4]
                self.assertEqual((event.max_row, people.max_row, plan.max_row), (2, 1, 1))
                header = [c.value for c in plan[1]]
                self.assertEqual((header[0], header[9], header[17]), ('ID', red, weight))
                self.assertEqual((people.freeze_panes, plan.freeze_panes, printed.freeze_panes), ('A2', 'A2', 'A4'))
                self.assertEqual(plan.column_dimensions['A'].number_format, '@')
                rules = {str(rule.sqref): rule.formula1 for rule in plan.data_validations.dataValidation}
                self.assertEqual(rules['J2:J1001 K2:K1001'], f"'{people_title}'!$B$2:$B$1001")
                self.assertEqual(rules['E2:E1001'], "'LiveScore'!$F$2:$F$2")
                self.assertEqual(rules['N2:N1001 P2:P1001'], "'LiveScore'!$G$2:$G$3")
                self.assertEqual(book['LiveScore']['G2'].value, 'Chris Probe')
                self.assertEqual({str(rule.sqref) for rule in people.data_validations.dataValidation}, {'N2:N1001'})
                self.assertTrue(printed['A1'].value.startswith(f"='{event_title}'!$A$2"))
                self.assertEqual(printed['A4'].value, f"=IF('{plan_title}'!$A2=\"\",\"\",'{plan_title}'!B2&\"\")")
                self.assertIn(f"INDEX('{people_title}'!$B$2:$B$1001,MATCH('{plan_title}'!J2,'{people_title}'!$A$2:$A$1001,0))",
                              printed['D4'].value)
                self.assertEqual([c.value for c in printed[3]][3:5], [red, {'de': 'Verein', 'en': 'Club', 'cs': 'Oddíl'}[language]])
                self.assertEqual(printed.max_row, 3 + 3 + xlsx_import.SPARE_ROWS)
                self.assertEqual((printed.print_title_rows, printed.print_area), ('$1:$3', f"'{print_title}'!$A$1:$N$36"))
                self.assertEqual((printed.page_setup.orientation, printed.page_setup.fitToWidth, printed.page_setup.fitToHeight),
                                 ('landscape', 1, 0))
                self.assertTrue(printed.sheet_properties.pageSetUpPr.fitToPage)
                # Eine unveränderte leere Vorlage ändert nichts.
                report = self.preview(response.content)
                self.assertEqual((report['errors'], [(s['kind'], s['unchanged']) for s in report['sheets']]), ([], [('event', 1)]))

    def test_texts_match_user_interface(self):
        source = (ROOT / 'static/i18n.js').read_text(encoding='utf-8')
        for index, language in enumerate(('en', 'cs')):
            body = source.split(f'  "{language}": {{', 1)[1].split('\n  }', 1)[0]
            available = {json.loads(f'"{k}"'): json.loads(f'"{v}"') for k, v in re.findall(
                r'^\s{4}"((?:[^"\\]|\\.)*)":\s*"((?:[^"\\]|\\.)*)"', body, re.M)}
            self.assertEqual({key: available.get(key) for key in xlsx_import.UI},
                             {key: texts[index] for key, texts in xlsx_import.UI.items()}, language)
        self.assertLessEqual(set(xlsx_import.COLUMN_TEXT.values()) | set(xlsx_import.SHEET_TEXT.values()), set(xlsx_import.UI))


class XlsxReadTest(XlsxTest):
    def test_plain_column_names_and_typed_cells(self):
        self.start(empty_event(BOXING))
        book = Workbook()
        people = book.active
        people.title = 'participants'
        people.append(['id', 'name', 'birth_date', 'height', 'reach', 'total_bouts', 'wins', 'losses', 'draws', 'stance'])
        people.append([7, 'Alex Muster', datetime(2004, 3, 2), 178.0, 180.5, 7, 5.0, 2, 0, 'Rechtsauslage'])
        people.append(['ben', 'Ben Beispiel', date(2005, 12, 20), None, None, None, None, None, None, 'southpaw'])
        plan = book.create_sheet('matches')
        plan.append(['id', 'order', 'date', 'time', 'play_area', 'participant_1', 'participant_2', 'weight_limit',
                     'weigh_in_1', 'weigh_in_2'])
        plan.append(['b1', 3.0, datetime(2026, 12, 19), time(18, 15), 'Ring', 7, 'Ben Beispiel', 75.0, 60.0, 74.2])
        # LibreOffice-Uhrzeit als Datum am Excel-Nullpunkt, Dauerformat und deutsches Datum als Text.
        plan.append(['b2', 4, '19.12.2026', datetime(1899, 12, 30, 19, 0), 'ring', None, None, None, None, None])
        plan.append(['b3', 5, date(2026, 12, 19), timedelta(hours=20, minutes=5), 'Ring', None, None, None, None, None])
        report, state = self.load(saved(book))
        self.assertEqual([(s['sheet'], len(s['created'])) for s in report['sheets']], [('participants', 2), ('matches', 3)])
        alex = state['participants'][0]
        self.assertEqual((alex['id'], alex['fields']), ('7', dict(birth_date='2004-03-02', height=178, reach=180.5,
                                                                 total_bouts=7, wins=5, losses=2, draws=0, stance='orthodox')))
        self.assertIsInstance(alex['fields']['wins'], int)
        self.assertEqual(state['participants'][1]['fields'], dict(birth_date='2005-12-20', stance='southpaw'))
        bouts = {m['id']: m for m in state['matches']}
        self.assertEqual((bouts['b1']['order'], bouts['b1']['time'], bouts['b1']['participant_1']), (3, '18:15:00', '7'))
        self.assertEqual(bouts['b1']['fields'], dict(weight_limit=75))
        self.assertEqual(bouts['b1']['participant_fields'], {'7': dict(weigh_in=60), 'ben': dict(weigh_in=74.2)})
        self.assertEqual([(bouts[b]['date'], bouts[b]['time']) for b in ('b2', 'b3')],
                         [('2026-12-19', '19:00:00'), ('2026-12-19', '20:05:00')])

    def test_renamed_participant_keeps_unchanged_schedule(self):
        # Am Wiegetag wird ein Name berichtigt; der Spielplan derselben Datei nennt noch den alten Namen.
        self.start(BOXING)
        book = book_of(self.download())
        self.assertEqual((book['Teilnehmer']['B2'].value, book['Spielplan']['J2'].value), ('Alex Muster', 'Alex Muster'))
        book['Teilnehmer']['B2'] = 'Alexander Muster'
        report, state = self.load(saved(book))
        self.assertEqual([(s['kind'], s['unchanged'], [(c['id'], [x['column'] for x in c['changes']]) for c in s['changed']])
                          for s in report['sheets']],
                         [('event', 1, []), ('participants', 3, [('alex-muster', ['name'])]), ('matches', 3, [])])
        self.assertEqual((state['participants'][0]['name'], state['matches'][0]['participant_1']),
                         ('Alexander Muster', 'alex-muster'))
        # Ein absichtlich geänderter Verweis auf einen neuen Teilnehmer derselben Datei gilt weiter.
        book = book_of(self.download())
        book['Teilnehmer']['B3'] = 'Benjamin Beispiel'
        book['Teilnehmer'].append(['neu-person', 'Neu Person'])
        book['Spielplan']['J3'] = 'Neu Person'
        report, state = self.load(saved(book))
        self.assertEqual([(s['kind'], [c['id'] for c in s['created']], [c['id'] for c in s['changed']]) for s in report['sheets']],
                         [('event', [], []), ('participants', ['neu-person'], ['ben-beispiel']), ('matches', [], ['bout-02'])])
        bouts = {m['id']: m for m in state['matches']}
        self.assertEqual((bouts['bout-01']['participant_2'], bouts['bout-02']['participant_1']), ('ben-beispiel', 'neu-person'))

    def test_midnight_and_boolean_cells(self):
        text = lambda value: xlsx_import.text_of(SimpleNamespace(value=value))
        self.assertEqual([text(datetime(1899, 12, 30)), text(datetime(1899, 12, 31, 0, 0)), text(datetime(2026, 12, 19)),
                          text(time(0)), text(True), text(False)],
                         ['00:00', '00:00', '2026-12-19', '00:00', 'true', 'false'])
        self.start(empty_event(BOXING))
        # Mit ISO-Datumszellen speichert openpyxl 00:00 als Datum am Excel-Nulltag, wie es manche Programme tun.
        book = Workbook(iso_dates=True)
        people = book.active
        people.title = 'participants'
        people.append(['id', 'name', 'club', 'short_name'])
        people.append(['alex', 'Alex Muster', True, False])
        plan = book.create_sheet('matches')
        plan.append(['id', 'date', 'time', 'play_area'])
        plan.append(['b1', datetime(2026, 12, 19), datetime(1899, 12, 30, 0, 0), 'Ring'])
        self.assertEqual(book_of(saved(book))['matches']['C2'].value, datetime(1899, 12, 30, 0, 0))
        _, state = self.load(saved(book))
        alex = state['participants'][0]
        self.assertEqual((alex['club'], alex['short_name']), ('true', 'false'))
        self.assertEqual((state['matches'][0]['date'], state['matches'][0]['time']), ('2026-12-19', '00:00:00'))

    def test_text_that_looks_like_a_formula_stays_text(self):
        self.start(emptied(boxing()))
        source = boxing()
        source.participants[0].name, source.participants[0].club = '=SUM(1)', '+49 Club'
        source.participants[0].short_name, source.participants[0].logo_path = '-X', '@logo'
        data = xlsx_import.workbook(source)
        sheet = zipfile.ZipFile(io.BytesIO(data)).read('xl/worksheets/sheet2.xml').decode()
        self.assertNotIn('<f>', sheet)
        people = book_of(data)['Teilnehmer']
        self.assertEqual([(c.value, c.data_type) for c in people[2][1:5]],
                         [('=SUM(1)', 's'), ('-X', 's'), ('DE', 's'), ('+49 Club', 's')])
        _, state = self.load(data)
        alex = state['participants'][0]
        self.assertEqual((alex['name'], alex['club'], alex['short_name'], alex['logo_path']), ('=SUM(1)', '+49 Club', '-X', '@logo'))
        self.assertEqual(state['matches'][0]['participant_1'], 'alex-muster')
        again = book_of(self.download())
        self.assertEqual((again['Teilnehmer']['B2'].data_type, again['Spielplan']['J2'].value), ('s', '=SUM(1)'))

    def test_errors_name_sheet_and_excel_row_and_nothing_is_saved(self):
        self.start(emptied(boxing()))
        book = book_of(xlsx_import.workbook(boxing()))
        book['Teilnehmer']['B3'] = None  # Name eines neuen Teilnehmers fehlt
        book['Teilnehmer']['E4'] = '=1+2'  # Formel statt Wert
        book['Teilnehmer']['T1'], book['Teilnehmer']['T2'] = 'Bemerkung', 'x'
        book['Spielplan']['C4'] = '2026-12-32'
        before = self.state()
        data = saved(book)
        errors = self.errors(data)
        self.assertEqual(errors[0], ('Teilnehmer', 1, 'Bemerkung', 'T1', 'Spalte ist unbekannt oder gehört nicht zum Sportprofil der Veranstaltung.'))
        book['Teilnehmer']['T1'] = book['Teilnehmer']['T2'] = None
        data = saved(book)
        errors = self.errors(data)
        self.assertEqual(errors[:2], [('Teilnehmer', 3, 'name', 'B3', 'Pflichtwert fehlt.'),
                                      ('Teilnehmer', 4, 'club', 'E4', 'Ungültiger Wert.')])
        self.assertIn(('Spielplan', 4, 'date', 'C4', 'Datum als JJJJ-MM-TT oder TT.MM.JJJJ angeben.'), errors)
        self.assertIn(('Spielplan', 2, 'participant_2', 'K2', 'Teilnehmer nicht vorhanden; zuerst die Teilnehmerliste importieren.'), errors)
        report = self.preview(data)
        self.assertEqual([e['value'] for e in report['sheets'][1]['errors']], ['', '=1+2'])
        self.assertEqual(report['errors'], [e for s in report['sheets'] for e in s['errors']])
        response = self.client.post('/api/v1/xlsx', json=dict(request_id=str(uuid4()), expected_revision=before['revision'],
                                                              **self.context(), content=encode(data),
                                                              preview_token=report['preview_token']))
        self.assertEqual((response.status_code, response.json()['detail']), (422, 'xlsx_invalid'))
        self.assertEqual(len(response.json()['errors']), len(errors))
        self.assertEqual(self.state(), before)

    def test_other_sheets_are_named_but_not_read(self):
        self.start(emptied(boxing()))
        data = xlsx_import.workbook(boxing())
        self.assertEqual(self.preview(data)['ignored_sheets'], [])
        book = book_of(data)
        book.create_sheet('Notizen', 0)['A1'] = 'id'
        book.create_sheet('Diagramm')
        book['Druckansicht'].title = 'Print view'
        report, state = self.load(saved(book))
        self.assertEqual(report['ignored_sheets'], ['Notizen', 'Diagramm'])
        self.assertEqual(state['ignored_sheets'], ['Notizen', 'Diagramm'])
        self.assertEqual(len(state['matches']), 3)
        self.assertNotIn('ignored_sheets', self.state())

    def test_oversized_sheets_are_rejected_before_their_cells_are_read(self):
        # openpyxl füllt jede Zeile bis zu ihrer letzten Zelle auf; ohne Grenze kostete das Minuten unter der Sperre.
        self.start(emptied(boxing()))
        for row, column in ((3, 16384), (3, xlsx_import.MAX_COLUMNS + 1), (xlsx_import.MAX_ROWS + 1, 1)):
            with self.subTest(row=row, column=column):
                book = book_of(xlsx_import.workbook(boxing()))
                for number in range(row, row + 3):
                    book['Teilnehmer'].cell(row=number, column=column).font = Font(bold=True)  # leer, nur formatiert
                self.assertEqual(self.errors(saved(book)), [(None, None, None, None, INVALID)])
        book = book_of(xlsx_import.workbook(boxing()))
        book['Teilnehmer'].cell(row=xlsx_import.MAX_ROWS, column=xlsx_import.MAX_COLUMNS).font = Font(bold=True)
        self.assertEqual(self.errors(saved(book)), [])

    def test_invalid_files_are_rejected_as_a_whole(self):
        self.start(emptied(boxing()))
        workbook = xlsx_import.workbook(boxing())
        macro = io.BytesIO()
        with zipfile.ZipFile(macro, 'w') as archive, zipfile.ZipFile(io.BytesIO(workbook)) as source:
            for item in source.infolist():
                archive.writestr(item, source.read(item))
            archive.writestr('xl/vbaProject.bin', b'macro')
        types = zipfile.ZipFile(io.BytesIO(workbook)).read('[Content_Types].xml').decode()
        renamed, enabled = io.BytesIO(), io.BytesIO()
        # Makros unter anderem Dateinamen, erkannt am Inhaltstyp; makrofähige Mappe auch ohne Makrodatei.
        for target, replace, extra in ((renamed, ('</Types>', '<Override PartName="/xl/macro.bin" '
                                                  'ContentType="application/vnd.ms-office.vbaProject"/></Types>'), True),
                                       (enabled, ('sheet.main+xml', 'sheet.macroEnabled.main+xml'), False)):
            self.assertIn(replace[0], types)
            with zipfile.ZipFile(target, 'w') as archive, zipfile.ZipFile(io.BytesIO(workbook)) as source:
                for item in source.infolist():
                    archive.writestr(item, types.replace(*replace) if item.filename == '[Content_Types].xml' else source.read(item))
                if extra:
                    archive.writestr('xl/macro.bin', b'macro')
        two = Workbook()
        two.active.title = 'participants'
        two.create_sheet('Teilnehmer')
        other = Workbook()
        other.active.title = 'Notizen'
        other.active['A1'] = 'id'
        for content, message in (('kein base64!', INVALID), (encode(b'PK\x03\x04 kaputt'), INVALID),
                                 (encode(macro.getvalue()), INVALID), (encode(renamed.getvalue()), INVALID),
                                 (encode(enabled.getvalue()), INVALID), (encode(saved(two)), INVALID),
                                 (encode(saved(other)), 'Datei enthält keine Einträge.')):
            report = self.preview(content)
            self.assertEqual(report['errors'], [dict(sheet=None, line=None, column=None, cell=None, value=None, message=message)])
            self.assertEqual(report['ignored_sheets'], ['Notizen'] if message != INVALID else [])
        too_large = 'A' * (4 * -(-xlsx_import.MAX_BYTES // 3) + 4)
        self.assertEqual(self.client.post('/api/v1/xlsx/preview', json=dict(self.context(), content=too_large)).status_code, 422)


class XlsxProtectionTest(XlsxTest):
    def test_running_and_finished_matches_survive_full_reimport(self):
        self.start(BOXING)
        self.request('live/select', match_id='bout-01')
        self.request('live/prepare', match_id='bout-01', participant_1='alex-muster', participant_2='ben-beispiel',
                     side_l='alex-muster', side_r='ben-beispiel')
        self.request('live/start', match_id='bout-01')
        live = self.client.get('/api/v1/live').json()
        data = self.download()
        report, _ = self.load(data)
        self.assertEqual([(s['kind'], s['unchanged'], s['created'], s['changed']) for s in report['sheets']],
                         [('event', 1, [], []), ('participants', 4, [], []), ('matches', 3, [], [])])
        after = self.client.get('/api/v1/live').json()
        self.assertEqual({k: v for k, v in after.items() if k not in ('source', 'revision')},
                         {k: v for k, v in live.items() if k not in ('source', 'revision')})
        book = book_of(data)
        book['Spielplan']['D2'] = '18:20'
        book['Teilnehmer']['E2'] = 'BC Anders'
        book['Veranstaltung']['D2'] = 'Andere Halle'
        self.assertEqual(self.errors(saved(book)), [
            ('Veranstaltung', 2, None, None, 'Konfiguration ist während eines vorbereiteten oder laufenden Spiels gesperrt.'),
            ('Teilnehmer', 2, None, None, 'Teilnehmer des vorbereiteten oder laufenden Spiels sind bis zum Spielende gesperrt.'),
            ('Spielplan', 2, None, None, 'Nur geplante Spiele können bearbeitet werden.')])
        # Ein Ergebnis übersteht den erneuten Import; geplante Spiele bleiben bearbeitbar.
        self.request('live/finish', match_id='bout-01', result=dict(winner_id='alex-muster', method='points', end_period=3))
        book = book_of(data)
        book['Spielplan']['D3'] = '18:50'
        report, state = self.load(saved(book))
        self.assertEqual([c['column'] for c in report['sheets'][2]['changed'][0]['changes']], ['time'])
        bout = {m['id']: m for m in state['matches']}
        self.assertEqual((bout['bout-01']['status'], bout['bout-01']['result']['winner_id'], bout['bout-02']['time']),
                         ('finished', 'alex-muster', '18:50:00'))
        book['Spielplan']['L2'] = 'Sieger Kampf 7'
        self.assertEqual(self.errors(saved(book)), [('Spielplan', 2, None, None, 'Nur geplante Spiele können bearbeitet werden.')])


class XlsxPermissionTest(unittest.TestCase):
    def test_operator_may_use_workbooks_and_anonymous_requests_are_rejected(self):
        with tempfile.TemporaryDirectory(dir=ARTIFACTS) as directory:
            root = Path(directory)
            users = {name: dict(role=name, password_hash=hash_password(name), default_password=True) for name in ('admin', 'operator')}
            (root / 'auth.yml').write_text(yaml.safe_dump(dict(users=users)))
            save(root / 'data/events/box.json', load(ROOT / 'examples/boxen-beispiel-2026.json'))
            (root / 'data/active-event.json').write_text(json.dumps(dict(active_event_id='box', selection_token=str(uuid4()))))
            with TestClient(create_app(data_dir=root / 'data', auth_config=AuthConfig(file=root / 'auth.yml'))) as client:
                self.assertEqual(client.get('/api/v1/xlsx').status_code, 401)
                self.assertEqual(client.post('/api/v1/xlsx/preview', json=dict(content='')).status_code, 401)
                self.assertEqual(client.post('/api/v1/xlsx', json=dict(content='')).status_code, 401)
                csrf = client.get('/api/auth/session').json()['csrf_token']
                client.post('/login', json=dict(username='operator', password='operator'), headers={'X-CSRF-Token': csrf}).raise_for_status()
                headers = {'X-CSRF-Token': client.get('/api/auth/session').json()['csrf_token']}
                book = book_of(client.get('/api/v1/xlsx').content)
                book['Teilnehmer']['E2'] = 'BC Operator'
                content = encode(saved(book))
                state = client.get('/api/v1/tournament').json()
                context = dict(event_id='box', selection_token=state['selection_token'])
                self.assertEqual(client.post('/api/v1/xlsx/preview', json=dict(context, content=content)).status_code, 403)
                report = client.post('/api/v1/xlsx/preview', json=dict(context, content=content), headers=headers).json()
                self.assertEqual(report['sheets'][1]['changed'][0]['changes'], [dict(column='club', old='BC Musterstadt', new='BC Operator')])
                response = client.post('/api/v1/xlsx', headers=headers, json=dict(
                    context, request_id=str(uuid4()), expected_revision=state['revision'], content=content,
                    preview_token=report['preview_token']))
                self.assertEqual(response.status_code, 200, response.text)
                self.assertEqual(response.json()['participants'][0]['club'], 'BC Operator')
                client.cookies.clear()
                self.assertEqual(client.get('/api/v1/live').status_code, 200)
                self.assertEqual(client.get('/api/v1/xlsx').status_code, 401)


if __name__ == '__main__':
    unittest.main()
