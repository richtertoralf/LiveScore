"""CSV-Listen für Teilnehmer und Spielplan (#33): Prüfung, Vorschau, Übernahme und Berechtigungen."""
from copy import deepcopy
import json
from pathlib import Path
import re
import tempfile
import unittest
from uuid import uuid4

from fastapi.testclient import TestClient
import yaml

from livescore.app import create_app
from livescore.auth import AuthConfig, hash_password
from livescore.storage import load, save
from tests.test_i18n import translations

ROOT = Path(__file__).resolve().parents[1]
ARTIFACTS = ROOT / '.test-artifacts'
ARTIFACTS.mkdir(exist_ok=True)
EXAMPLES = ROOT / 'examples/csv'
BOXING = json.loads((ROOT / 'examples/boxen-beispiel-2026.json').read_text(encoding='utf-8'))


def empty_event(data, **event):
    """Veranstaltung mit Profil, Play Areas und Referees, aber ohne Teilnehmer und Spiele."""
    data = deepcopy(data)
    data['event'].update(event)
    data.update(participants=[], matches=[], events=[], active_match_id=None, revision=0)
    return data


class CsvImportTest(unittest.TestCase):
    def setUp(self, data=None):
        self.temp = tempfile.TemporaryDirectory(dir=ARTIFACTS)
        self.addCleanup(self.temp.cleanup)
        directory = Path(self.temp.name)
        (directory / 'events').mkdir()
        (directory / 'events' / 'box.json').write_text(json.dumps(data or empty_event(BOXING), ensure_ascii=False), encoding='utf-8')
        self.client = TestClient(create_app(auth_config=AuthConfig(enabled=False), data_dir=directory)).__enter__()
        self.addCleanup(lambda: self.client.__exit__(None, None, None))
        state = self.state()
        self.client.post('/api/v1/event-catalog/select', json=dict(
            request_id=str(uuid4()), catalog_session=state['stream_id'],
            selection_token=state['selection_token'], event_id='box')).raise_for_status()

    def state(self):
        return self.client.get('/api/v1/tournament').json()

    def context(self):
        state = self.state()
        return dict(event_id=state['active_event_id'], selection_token=state['selection_token'])

    def request(self, operation, status=200, **fields):
        state = self.state()
        response = self.client.post('/api/v1/' + operation, json=dict(
            request_id=str(uuid4()), expected_revision=state['revision'], **self.context(), **fields))
        self.assertEqual(response.status_code, status, response.text)
        return response.json()

    def preview(self, kind, content):
        response = self.client.post(f'/api/v1/csv/{kind}/preview', json=dict(self.context(), content=content))
        self.assertEqual(response.status_code, 200, response.text)
        return response.json()

    def load(self, kind, content, status=200, **changes):
        """Vorschau prüfen und übernehmen, wie die Oberfläche es tut."""
        report = self.preview(kind, content)
        self.assertEqual(report['errors'], [])
        return report, self.request('csv/' + kind, status, content=content,
                                    preview_token=report['preview_token'], **changes)

    def example(self, name):
        return (EXAMPLES / name).read_text(encoding='utf-8')

    def errors(self, kind, content):
        return [(e['line'], e['column'], e['message']) for e in self.preview(kind, content)['errors']]

    def boxing_lists(self):
        self.load('participants', self.example('boxen-teilnehmer.csv'))
        self.load('matches', self.example('boxen-kampfplan.csv'))

    def test_event_csv_preview_for_creation_and_manual_update_without_profile(self):
        csv = self.example('veranstaltung.csv')
        before = self.state()
        report = self.client.post('/api/v1/csv/event/preview', json=dict(content=csv)).raise_for_status().json()
        self.assertEqual(self.state(), before)
        self.assertEqual(report['errors'], [])
        event = dict(name='Beispielturnier', sport='Volleyball', organizer='SV Musterstadt',
                     location='Musterhalle', date_from='2026-12-19', date_to='2026-12-19', start_time='18:30',
                     timezone='Europe/Berlin', logo_path='logos/turnier.svg', organizer_logo_path='logos/verein.svg')
        self.assertEqual(report['event'], event)
        path = '/api/v1/event-catalog/'
        def catalog(action, **fields):
            return self.client.post(path + action, json=dict(request_id=str(uuid4()),
                catalog_session=before['stream_id'], **fields)).raise_for_status().json()
        created = catalog('create', event=report['event'])['created_event_id']
        catalog('select', event_id=created, selection_token=before['selection_token'])
        self.assertIsNone(self.state()['event']['sport_profile'])
        for endpoint in ('live', 'schedule'):
            self.assertEqual(self.client.get('/api/v1/' + endpoint).json()['event'], event)
        export = self.client.get(path + created + '/export').json()
        preview = self.client.post(path + 'import/preview', json=dict(json_text=json.dumps(export))).json()
        self.assertEqual({k: preview['event'][k] for k in event}, event)
        self.assertEqual(self.preview('event', self.client.get('/api/v1/csv/event').text)['unchanged'], 1)
        # Ein älterer Client kennt die zusätzlichen optionalen Felder noch nicht.
        self.request('config/event', data=dict(name='Korrektur', location='Halle 2',
                                              date_from=event['date_from'], date_to=event['date_to']))
        self.assertEqual(self.client.get('/api/v1/live').json()['event'], dict(event, name='Korrektur', location='Halle 2'))

    def test_event_csv_partial_correction_preserves_card_and_private_fields(self):
        self.boxing_lists()
        before = self.state()
        report, state = self.load('event', 'organizer;start_time;location;date_from\n"Team; A";0:00;;19.12.2026\n')
        self.assertEqual({c['column'] for c in report['changed'][0]['changes']}, {'organizer','start_time','location'})
        for key in ('participants', 'matches', 'referees', 'play_areas'):
            self.assertEqual(state[key], before[key])
        self.assertEqual(state['event'], dict(before['event'], organizer='Team; A', start_time='00:00', location=''))
        self.assertEqual(self.client.get('/api/v1/live').json()['event']['sport'], 'boxing')
        self.load('event', 'start_time,sport\n,Boxen\n')
        self.assertIsNone(self.state()['event']['start_time'])
        self.assertEqual(self.client.get('/api/v1/schedule').json()['event']['sport'], 'Boxen')
        self.request('live/start-planned', match_id='bout-01')
        self.assertTrue(self.errors('event', 'organizer\nSperre\n'))
        # Eine unveränderte Zeile bleibt zulässig, wie bei Teilnehmern und Spielen.
        self.assertEqual(self.preview('event', self.client.get('/api/v1/csv/event').text)['unchanged'], 1)
        self.assertEqual(self.state()['event']['organizer'], 'Team; A')

    def test_event_csv_rejects_bad_rows_and_stale_changes(self):
        self.boxing_lists()
        before = self.state()
        for content in ('name\nA\nB\n', 'start_time\n25:00\n', 'date_to\n18.12.2026\n',
                        'date_from;date_to\n2026-12-20;2026-12-20\n', 'sport_profile\ntest\n',
                        'schedule_published\ntrue\n', 'location;location\nA;B\n', 'name;sport\n;Test\n'):
            self.assertTrue(self.errors('event', content), content)
            self.request('csv/event', 422, content=content, preview_token='0'*64)
        self.assertEqual(before, self.state())
        content = 'organizer\nGeplant\n'
        token = self.preview('event', content)['preview_token']
        self.load('event', 'organizer\nKorrektur\n')
        self.request('csv/event', 409, content=content, preview_token=token)
        self.assertEqual(self.state()['event']['organizer'], 'Korrektur')

    def test_bout_counts_import_warn_and_keep_blanks_separate_from_zero(self):
        report, state = self.load('participants',
                                  'id;name;total_bouts;wins;losses;draws\n'
                                  'a;Beispiel A;7;4;2;0\nb;Beispiel B;0;;;\n')
        self.assertEqual([(w['line'], w['id']) for w in report['warnings']], [(2, 'a')])
        self.assertEqual(state['bout_record_warnings'], ['a'])
        self.assertEqual(state['participants'][0]['fields']['draws'], 0)
        self.assertEqual(state['participants'][1]['fields'], {'total_bouts': 0})
        report, state = self.load('participants', 'id;total_bouts\na;6\n')
        self.assertEqual((report['warnings'], state['bout_record_warnings']), ([], []))
        for value in ('-1', '0,5'):
            self.assertEqual(self.errors('participants', f'id;wins\na;{value}\n'),
                             [(2, 'wins', 'Kampfstatistik benötigt nichtnegative ganze Zahlen.')])

    def test_boxing_lists_import_and_reimport_without_duplicates(self):
        report, _ = self.load('participants', self.example('boxen-teilnehmer.csv'))
        self.assertEqual([e['id'] for e in report['created']][:2], ['alex-muster', 'ben-beispiel'])
        report, _ = self.load('matches', self.example('boxen-kampfplan.csv'))
        self.assertEqual([(e['line'], e['label']) for e in report['created']][2],
                         (4, '#3 · 2026-12-19 19:15 · Fritz Fiktiv – Sieger Kampf 2'))
        state = self.state()
        people = {p['id']: p for p in state['participants']}
        # Excel-Formate: deutsches Datum, Dezimalkomma, Auswahl über Bezeichnung oder ID.
        self.assertEqual(people['alex-muster']['fields'], dict(first_name='Alex', last_name='Muster', nation_code='GER',
                                                               birth_date='2004-03-02', height=178, stance='orthodox'))
        self.assertEqual(people['fritz-fiktiv']['fields']['stance'], 'southpaw')
        self.assertEqual(people['dana-test']['club'], '')
        bouts = {m['id']: m for m in state['matches']}
        self.assertEqual(bouts['bout-01']['participant_fields'], {'alex-muster': {'weigh_in': 74.2}, 'ben-beispiel': {'weigh_in': 74.8}})
        self.assertEqual(bouts['bout-01']['official_roles'], {'ref-1': 'referee', 'judge-1': 'judge'})
        self.assertEqual(bouts['bout-01']['fields']['weight_limit_type'], 'max')
        self.assertEqual((bouts['bout-02']['participant_1'], bouts['bout-02']['participant_2']), ('dana-test', 'gina-gedacht'))
        self.assertEqual((bouts['bout-03']['participant_2'], bouts['bout-03']['placeholder_2']), (None, 'Sieger Kampf 2'))
        self.assertEqual(bouts['bout-03']['participant_fields'], {'fritz-fiktiv': {'weigh_in': 94.1}})
        self.assertEqual([m['id'] for m in self.client.get('/api/v1/schedule').json()['matches']], ['bout-01', 'bout-02', 'bout-03'])
        # Gleiche Dateien erneut: keine Duplikate, nichts zu übernehmen.
        for kind, name in (('participants', 'boxen-teilnehmer.csv'), ('matches', 'boxen-kampfplan.csv')):
            again = self.preview(kind, self.example(name))
            self.assertEqual((again['created'], again['changed'], again['unchanged']), ([], [], len(state[kind])))
        self.assertEqual(len(self.state()['participants']), 6)

    def test_template_has_all_columns_and_round_trips(self):
        empty = self.client.get('/api/v1/csv/participants')
        self.assertEqual(empty.headers['content-type'], 'text/csv; charset=utf-8')
        self.assertIn('attachment; filename="box-participants.csv"', empty.headers['content-disposition'])
        self.assertEqual(empty.text, '﻿id;name;short_name;country_code;club;logo_path;first_name;last_name;'
                                     'nation_code;birth_date;height;reach;record;stance;birth_year;'
                                     'total_bouts;wins;losses;draws\r\n')
        self.boxing_lists()
        matches = self.client.get('/api/v1/csv/matches').text
        header, first = matches.split('\r\n')[:2]
        self.assertIn(';official_1;official_role_1;official_2;official_role_2;weight_category;', header)
        self.assertTrue(header.endswith(';gender_category;time_status;weigh_in_1;weigh_in_2;planned_weight_1;planned_weight_2'))
        self.assertNotIn('age', header.split(';'))
        self.assertEqual(first, 'bout-01;1;2026-12-19;18:15;Ring;;;Vorkampf;;Alex Muster;Ben Beispiel;Noch offen;Noch offen;'
                                'Chris Probe;referee;Fritzi Vorlage;judge;75 kg;75;max;Elite;3;180;60;;;74,2;74,8;;')
        for kind in ('participants', 'matches'):
            report = self.preview(kind, self.client.get('/api/v1/csv/' + kind).text)
            self.assertEqual((report['errors'], report['created'], report['changed']), ([], [], []))

    def test_reimport_shows_overwritten_corrections_and_keeps_other_values(self):
        self.boxing_lists()
        alex = next(p for p in self.state()['participants'] if p['id'] == 'alex-muster')
        self.request('config/participants', data=dict(alex, club='BC Korrigiert', logo_path='logos/alex.png'))
        report = self.preview('participants', self.example('boxen-teilnehmer.csv'))
        self.assertEqual(report['changed'], [dict(line=2, id='alex-muster', label='Alex Muster', changes=[
            dict(column='club', old='BC Korrigiert', new='BC Musterstadt')])])
        self.assertEqual(report['unchanged'], 5)
        # Nur vorhandene Spalten zählen: eine Wiegeliste ändert weder Paarung noch Logo.
        self.load('matches', 'id;weigh_in_1;weigh_in_2\nbout-02;59,4;\n')
        bout = next(m for m in self.state()['matches'] if m['id'] == 'bout-02')
        self.assertEqual(bout['participant_fields'], {'dana-test': {'weigh_in': 59.4}})
        self.assertEqual(bout['official_roles'], {'ref-1': 'referee'})
        self.load('participants', self.example('boxen-teilnehmer.csv'))
        alex = next(p for p in self.state()['participants'] if p['id'] == 'alex-muster')
        self.assertEqual((alex['club'], alex['logo_path']), ('BC Musterstadt', 'logos/alex.png'))

    def test_errors_name_line_column_and_nothing_is_saved(self):
        self.load('participants', self.example('boxen-teilnehmer.csv'))
        self.request('config/participants', data=dict(id='zweite-dana', name='dana test'))
        bad = ('id;date;time;play_area;participant_1;participant_2;official_1;official_role_1;weight_limit;weight_limit_type;weigh_in_2\n'
               'b1;19.12.2026;18:15;Ring;alex-muster;niemand;;;;;\n'
               'b2;2026-12-32;18:15;Ring;;;;;;;\n'
               'b3;2026-12-19;25:00;Ring;;;;;;;\n'
               'b4;2026-12-19;18:00;Ring;;;;;7O;;\n'
               'b5;2026-12-19;18:00;Ring;;;;;;genau;\n'
               'b6;2026-12-19;18:00;Ring;Dana Test;;;;;;\n'
               'b7;2026-12-19;18:00;;;;;;;;\n'
               'b1;2026-12-19;18:00;Ring;;;;;;;\n'
               'b 9;2026-12-19;18:00;Ring;;;;;;;\n'
               'b10;2026-12-20;18:00;Ring;;;;;;;\n'
               'b11;2026-12-19;18:00;Ring;;;;judge;;;\n'
               'b12;2026-12-19;18:00;Ring;;;' + 'x' * 201 + ';;;;\n'
               'b13;2026-12-19;18:00;Ring;alex-muster;alex-muster;;;;;\n'
               'b14;2026-12-19;18:00;Ring;;;;;;;80\n'
               'b15;2026-12-19;18:00;Ring;;;;;;;;zu viel\n'
               ';;;;;;;;;;\n')
        revision = self.state()['revision']
        self.assertEqual(self.errors('matches', bad), [
            (2, 'participant_2', 'Teilnehmer nicht vorhanden; zuerst die Teilnehmerliste importieren.'),
            (3, 'date', 'Datum als JJJJ-MM-TT oder TT.MM.JJJJ angeben.'),
            (4, 'time', 'Uhrzeit als HH:MM angeben.'),
            (5, 'weight_limit', 'Zahl erwartet, etwa 74,5 oder 74.5.'),
            (6, 'weight_limit_type', 'Wert ist keine Auswahl des Sportprofils.'),
            (7, 'participant_1', 'Name ist mehrdeutig; ID verwenden.'),
            (8, 'play_area', 'Pflichtwert fehlt.'),
            (9, 'id', 'ID kommt in der Datei mehrfach vor.'),
            (10, 'id', 'Ungültige ID: Buchstaben, Ziffern, - und _, höchstens 80 Zeichen.'),
            (11, None, 'Spiel muss innerhalb der Veranstaltungsdaten liegen.'),
            (12, 'official_role_1', 'Funktion ohne Official.'),
            (13, 'official_1', 'Text ist zu lang.'),
            (14, None, 'Paarung benötigt verschiedene, bekannte Teilnehmer.'),
            (15, 'weigh_in_2', 'Wert benötigt einen Teilnehmer an dieser Position.'),
            (16, None, 'Wert ohne Spaltenname; Zeile hat mehr Werte als die Kopfzeile.')])
        report = self.preview('matches', bad)
        response = self.client.post('/api/v1/csv/matches', json=dict(
            request_id=str(uuid4()), expected_revision=revision, **self.context(), content=bad, preview_token=report['preview_token']))
        self.assertEqual(response.status_code, 422)
        self.assertEqual(response.json()['detail'], 'csv_invalid')
        self.assertEqual(len(response.json()['errors']), 15)
        self.assertEqual((self.state()['revision'], self.state()['matches']), (revision, []))
        self.assertEqual(self.errors('participants', 'id;name\nneu;Alex Muster\nneu2;\nneu3;' + 'x' * 201 + '\n'), [
            (2, 'name', 'Name ist bereits unter einer anderen ID vorhanden; ID aus der heruntergeladenen Liste verwenden.'),
            (3, 'name', 'Pflichtwert fehlt.'), (4, 'name', 'Text ist zu lang.')])
        self.assertEqual(self.errors('participants', 'id;country_code\nalex-muster;DEU\nneu;DE\n'), [
            (2, 'country_code', 'Ländercode: zwei Buchstaben, etwa DE.'), (3, 'name', 'Pflichtwert fehlt.')])

    def test_schedule_creates_missing_play_areas_by_name(self):
        """Ein Spielplan richtet fehlende Play Areas ein; vorhandene trifft er per ID oder Name, auch ohne Groß-/Kleinschreibung."""
        self.setUp(BOXING)
        state = self.state()
        csv = ('id;date;time;play_area;participant_1;participant_2\n'
               f'bout-new-1;2026-12-19;20:00;Ring Süd;{state["participants"][0]["id"]};{state["participants"][1]["id"]}\n'
               f'bout-new-2;2026-12-19;20:30;ring süd;{state["participants"][2]["id"]};{state["participants"][3]["id"]}\n'
               f'bout-new-3;2026-12-19;21:00;{state["play_areas"][0]["label"].upper()};{state["participants"][0]["id"]};{state["participants"][2]["id"]}\n')
        report, _ = self.load('matches', csv)
        self.assertEqual((len(report['created']), report['play_areas']), (3, ['Ring Süd']))
        areas = {a['id']: a['label'] for a in self.state()['play_areas']}
        self.assertEqual(areas['ring-sud'], 'Ring Süd')
        self.assertEqual(len(areas), len(state['play_areas']) + 1)
        matches = {m['id']: m['play_area_id'] for m in self.state()['matches']}
        self.assertEqual((matches['bout-new-1'], matches['bout-new-2'], matches['bout-new-3']),
                         ('ring-sud', 'ring-sud', state['play_areas'][0]['id']))
        self.assertEqual(self.preview('matches', csv)['play_areas'], [])
        # Officials ebenso: ein neuer Name legt den Referee an, ein vorhandener wird getroffen.
        csv = ('id;date;time;play_area;participant_1;participant_2;official_1;official_2\n'
               'bout-new-1;2026-12-19;20:00;Ring Süd;;;Neue Richterin;' + state['referees'][0]['name'] + '\n')
        report, _ = self.load('matches', csv)
        self.assertEqual((report['play_areas'], report['referees']), ([], ['Neue Richterin']))
        match = next(m for m in self.state()['matches'] if m['id'] == 'bout-new-1')
        self.assertEqual(match['officials'], ['neue-richterin', state['referees'][0]['id']])

    def test_header_and_format_errors(self):
        self.assertEqual(self.errors('participants', 'id;name;name;bogus;age\n'), [
            (1, 'name', 'Spalte kommt mehrfach vor.'), (1, 'bogus', 'Spalte ist unbekannt oder gehört nicht zum Sportprofil der Veranstaltung (Konfiguration → Sportprofil).'), (1, 'age', 'Spalte ist unbekannt oder gehört nicht zum Sportprofil der Veranstaltung (Konfiguration → Sportprofil).')])
        self.assertEqual(self.errors('participants', 'name\nAlex\n'), [(1, 'id', 'Spalte id fehlt.')])
        self.assertEqual(self.errors('matches', 'id;official_role_2\nb1;judge\n'),
                         [(1, 'official_role_2', 'Spalte official_role_N benötigt die Spalte official_N.')])
        self.assertEqual(self.errors('participants', ''), [(1, None, 'Datei ist leer oder ohne Kopfzeile.')])
        self.assertEqual(self.errors('participants', 'id;name\n;\n'), [(1, None, 'Datei enthält keine Einträge.')])
        self.assertEqual(self.errors('participants', 'id;name\n"a;b\n'), [(2, None, 'CSV-Format ungültig; Anführungszeichen prüfen.')])
        # Komma als Trennzeichen, Anführungszeichen, CRLF und BOM wie aus Tabellenprogrammen.
        report = self.preview('participants', '﻿id,name,club\r\nteam-a,"Team A, Nord","Verein ""Süd"""\r\n,,\r\n')
        self.assertEqual((report['errors'], [e['label'] for e in report['created']]), ([], ['Team A, Nord']))

    def test_preview_token_context_and_retry(self):
        content = self.example('boxen-teilnehmer.csv')
        report = self.preview('participants', content)
        stale = dict(content=content, preview_token=report['preview_token'])
        self.request('config/participants', data=dict(id='alex-muster', name='Schon da'))
        self.assertEqual(self.request('csv/participants', 409, **stale)['detail'],
                         'CSV-Vorschau ist nicht mehr aktuell. Datei erneut prüfen.')
        self.assertEqual(self.client.post('/api/v1/csv/participants/preview', json=dict(
            event_id='box', selection_token=str(uuid4()), content=content)).status_code, 409)
        report = self.preview('participants', content)
        state = self.state()
        body = dict(request_id=str(uuid4()), expected_revision=state['revision'], **self.context(),
                    content=content, preview_token=report['preview_token'])
        first = self.client.post('/api/v1/csv/participants', json=body)
        retry = self.client.post('/api/v1/csv/participants', json=body)
        self.assertEqual((first.status_code, retry.status_code), (200, 200))
        self.assertEqual(retry.json()['revision'], state['revision'] + 1)
        self.assertEqual(len(self.state()['participants']), 6)

    def test_running_match_locks_only_its_entries(self):
        self.boxing_lists()
        self.request('live/select', match_id='bout-01')
        self.request('live/prepare', match_id='bout-01', participant_1='alex-muster', participant_2='ben-beispiel',
                     side_l='alex-muster', side_r='ben-beispiel')
        self.request('live/start', match_id='bout-01')
        live = self.client.get('/api/v1/live').json()
        state = self.state()
        # Unveränderte Zeilen des laufenden Kampfes stören nicht; andere Kämpfe bleiben bearbeitbar.
        self.load('matches', self.example('boxen-kampfplan.csv').replace('19:15', '19:30'))
        self.load('participants', 'id;name;club\ngina-gedacht;Gina Gedacht;TJ Nový\nneu-1;Hana Hypothese;\n')
        self.request('config/participants', data=dict(id='dana-test', name='Dana Test', club='BC Neu'))
        self.request('config/referees', data=dict(id='ref-2', name='Rita Reserve'))
        self.request('config/matches', data=dict(id='bout-04', date='2026-12-19', time='20:00', play_area_id='ring',
                                                 participant_1='alex-muster', participant_2='neu-1'))
        self.assertEqual(self.errors('participants', 'id;name;club\nalex-muster;Alex Muster;BC Anders\n'),
                         [(2, None, 'Teilnehmer des vorbereiteten oder laufenden Spiels sind bis zum Spielende gesperrt.')])
        self.assertEqual(self.errors('matches', 'id;time\nbout-01;18:20\n'),
                         [(2, None, 'Nur geplante Spiele können bearbeitet werden.')])
        self.request('config/participants', 409, data=dict(id='ben-beispiel', name='Ben B.'))
        self.request('config/referees', 409, data=dict(id='ref-1', name='Chris P.'))
        self.request('config/event', 409, data=state['event'])
        self.request('config/play-areas', 409, data=dict(id='ring-2', label='Ring 2'))
        # Eine neue Play Area aus dem Spielplan ebenso; ein neuer Official für einen anderen Kampf geht.
        self.assertEqual(self.errors('matches', 'id;date;time;play_area\nbout-05;2026-12-19;20:30;Ring 2\n'),
                         [(2, 'play_area', 'Konfiguration ist während eines vorbereiteten oder laufenden Spiels gesperrt.')])
        report, _ = self.load('matches', 'id;date;time;play_area;official_1\nbout-05;2026-12-19;20:30; ring ;Neue Richterin\n')
        self.assertEqual((report['play_areas'], report['referees']), ([], ['Neue Richterin']))
        after = self.client.get('/api/v1/live').json()
        self.assertEqual({k: v for k, v in after.items() if k not in ('source', 'revision')},
                         {k: v for k, v in live.items() if k not in ('source', 'revision')})
        # Ein bestätigtes Ergebnis übersteht den erneuten Import des Kampfplans.
        self.request('live/finish', match_id='bout-01', result=dict(winner_id='alex-muster', method='points', end_period=3))
        self.load('matches', self.example('boxen-kampfplan.csv'))
        bout = next(m for m in self.state()['matches'] if m['id'] == 'bout-01')
        self.assertEqual((bout['status'], bout['result']['winner_id']), ('finished', 'alex-muster'))
        self.load('participants', 'id;name;club\nalex-muster;Alex Muster;BC Anders\n')

    def test_blind_football_teams_and_schedule(self):
        prague = load(ROOT / 'imports/prague-2026.json').model_dump(mode='json')
        data = empty_event(prague, name='Blindenfußball-Beispielturnier 2027', date_from='2027-05-15', date_to='2027-05-16')
        data['referees'] = BOXING['referees']
        self.tearDown(); self.doCleanups(); self.setUp(data)
        report, _ = self.load('participants', self.example('blindenfussball-teams.csv'))
        self.assertEqual(len(report['created']), 4)
        self.load('matches', self.example('blindenfussball-spielplan.csv'))
        state = self.state()
        first, final = state['matches'][0], state['matches'][2]
        self.assertEqual((first['play_area_id'], first['stage'], first['round'], first['officials']),
                         ('field-1', 'Gruppenphase', 'Gruppe A', ['ref-1', 'judge-1']))
        self.assertEqual((final['participant_1'], final['placeholder_1'], final['officials']), (None, 'Sieger Spiel 1', []))
        self.assertEqual(next(p for p in state['participants'] if p['id'] == 'team-sued')['short_name'], 'SÜD')
        self.assertNotIn('official_role_1', self.client.get('/api/v1/csv/matches').text)

    def test_prague_event_round_trips_unchanged(self):
        self.tearDown(); self.doCleanups(); self.setUp(load(ROOT / 'imports/prague-2026.json').model_dump(mode='json'))
        before = self.state()
        for kind in ('participants', 'matches'):
            text = self.client.get('/api/v1/csv/' + kind).text
            report = self.preview(kind, text)
            self.assertEqual((report['errors'], report['created'], report['changed']), ([], [], []), kind)
            self.assertEqual(report['unchanged'], len(before[kind]))
        self.assertIn('official_3', self.client.get('/api/v1/csv/matches').text.split('\r\n')[0].split(';'))
        self.assertEqual(self.state(), before)

    def test_all_csv_messages_exist_in_all_languages(self):
        source = (ROOT / 'livescore/csv_import.py').read_text(encoding='utf-8')
        messages = set(re.findall(r"'([A-ZÄÖÜ][^'\n]*\.)'", source)) - {'Value error, '}
        self.assertGreater(len(messages), 25)
        for lang, available in translations().items():
            self.assertEqual(messages - available, set(), lang)
            self.assertIn('csv_invalid', available)


class CsvPermissionTest(unittest.TestCase):
    def test_operator_imports_without_admin_and_requests_need_login_and_csrf(self):
        with tempfile.TemporaryDirectory(dir=ARTIFACTS) as directory:
            root = Path(directory)
            users = {name: dict(role=name, password_hash=hash_password(name), default_password=True) for name in ('admin', 'operator')}
            (root / 'auth.yml').write_text(yaml.safe_dump(dict(users=users)))
            save(root / 'data/events/box.json', load(ROOT / 'examples/boxen-beispiel-2026.json'))
            (root / 'data/active-event.json').write_text(json.dumps(dict(active_event_id='box', selection_token=str(uuid4()))))
            with TestClient(create_app(data_dir=root / 'data', auth_config=AuthConfig(file=root / 'auth.yml'))) as client:
                self.assertEqual(client.get('/api/v1/csv/participants').status_code, 401)
                csrf = client.get('/api/auth/session').json()['csrf_token']
                client.post('/login', json=dict(username='operator', password='operator'), headers={'X-CSRF-Token': csrf}).raise_for_status()
                headers = {'X-CSRF-Token': client.get('/api/auth/session').json()['csrf_token']}
                self.assertIn('alex-muster;Alex Muster', client.get('/api/v1/csv/participants').text)
                state = client.get('/api/v1/tournament').json()
                context = dict(event_id='box', selection_token=state['selection_token'])
                content = 'id;name;club\nalex-muster;Alex Muster;BC Operator\n'
                self.assertEqual(client.post('/api/v1/csv/participants/preview', json=dict(context, content=content)).status_code, 403)
                report = client.post('/api/v1/csv/participants/preview', json=dict(context, content=content), headers=headers).json()
                self.assertEqual(report['changed'][0]['changes'], [dict(column='club', old='BC Musterstadt', new='BC Operator')])
                response = client.post('/api/v1/csv/participants', headers=headers, json=dict(
                    context, request_id=str(uuid4()), expected_revision=state['revision'], content=content,
                    preview_token=report['preview_token']))
                self.assertEqual(response.status_code, 200, response.text)
                self.assertEqual(response.json()['participants'][0]['club'], 'BC Operator')
                # Die öffentliche Live-API bleibt lesbar; die Listen mit privaten Werten nicht.
                client.cookies.clear()
                self.assertEqual(client.get('/api/v1/live').status_code, 200)
                self.assertEqual(client.get('/api/v1/csv/participants').status_code, 401)


if __name__ == '__main__':
    unittest.main()
