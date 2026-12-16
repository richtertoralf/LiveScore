"""Öffentlicher Spielplan, Profilfelder und bestätigte Ergebnisse (#29)."""
from copy import deepcopy
import json
from pathlib import Path
import re
import tempfile
import unittest
from uuid import uuid4

from fastapi.testclient import TestClient

from livescore.auth import AuthConfig
from livescore.app import create_app

ROOT = Path(__file__).resolve().parents[1]
ARTIFACTS = ROOT / '.test-artifacts'
ARTIFACTS.mkdir(exist_ok=True)
BOXING = json.loads((ROOT / 'examples/boxen-beispiel-2026.json').read_text(encoding='utf-8'))
RESULT = dict(winner_id='alex-muster', method='points', end_period=3, votes={'alex-muster': 4, 'ben-beispiel': 1})


class ScheduleTest(unittest.TestCase):
    def setUp(self, data=BOXING):
        self.temp = tempfile.TemporaryDirectory(dir=ARTIFACTS)
        self.addCleanup(self.temp.cleanup)
        self.directory = Path(self.temp.name)
        (self.directory / 'events').mkdir()
        (self.directory / 'events' / 'box.json').write_text(json.dumps(data, ensure_ascii=False), encoding='utf-8')
        self.client = TestClient(create_app(auth_config=AuthConfig(enabled=False), data_dir=self.directory)).__enter__()
        self.addCleanup(lambda: self.client.__exit__(None, None, None))
        state = self.state()
        self.client.post('/api/v1/event-catalog/select', json=dict(
            request_id=str(uuid4()), catalog_session=state['stream_id'],
            selection_token=state['selection_token'], event_id='box')).raise_for_status()

    def state(self):
        return self.client.get('/api/v1/tournament').json()

    def schedule(self):
        response = self.client.get('/api/v1/schedule')
        self.assertEqual(response.headers['cache-control'], 'no-store')
        return response.json()

    def live(self):
        return self.client.get('/api/v1/live').json()

    def request(self, operation, status=200, **fields):
        s = self.state()
        body = dict(request_id=str(uuid4()), expected_revision=s['revision'], event_id=s['active_event_id'],
                    selection_token=s['selection_token'], **fields)
        response = self.client.post('/api/v1/' + operation, json=body)
        self.assertEqual(response.status_code, status, response.text)
        return response.json()

    def action(self, operation, status=200, match_id='bout-01', **fields):
        return self.request('live/' + operation, status, match_id=match_id, **fields)

    def start(self, side_l='alex-muster', side_r='ben-beispiel'):
        self.action('select')
        self.action('prepare', participant_1='alex-muster', participant_2='ben-beispiel', side_l=side_l, side_r=side_r)
        self.action('start')

    def bout(self, schedule, match_id):
        return next(m for m in schedule['matches'] if m['id'] == match_id)

    def test_documented_schedule_example_matches_real_requests(self):
        blocks = [json.loads(b) for b in re.findall(r'```json\n(.*?)\n```', (ROOT / 'docs/API.md').read_text(), re.S)]
        expected = next(b for b in blocks if 'matches' in b)
        self.start()
        self.action('finish', result=RESULT)
        self.action('select', match_id='bout-02')
        actual = self.schedule()
        self.assertEqual(set(actual['source']), {'available', 'instance_id', 'revision', 'event_id', 'selection_token'})
        expected['source'] = actual['source']
        self.assertEqual(actual, expected)

    def test_without_event_and_before_release(self):
        with tempfile.TemporaryDirectory(dir=ARTIFACTS) as directory:
            with TestClient(create_app(auth_config=AuthConfig(enabled=False), data_dir=Path(directory))) as client:
                empty = client.get('/api/v1/schedule').json()
        self.assertEqual({k: v for k, v in empty.items() if k != 'source'},
                         dict(revision=0, published=False, event=None, timezone=None, sport_profile=None, matches=[]))
        event = dict(BOXING['event'], schedule_published=False)
        self.request('config/event', data=event)
        hidden = self.schedule()
        self.assertFalse(hidden['published']); self.assertEqual(hidden['matches'], [])
        self.assertEqual(hidden['timezone'], 'Europe/Berlin')
        self.assertEqual(hidden['sport_profile'], self.live()['sport_profile'])
        self.assertEqual(hidden['event'], self.live()['event'])
        self.assertEqual(hidden['event'], dict(
            name=event['name'], location=event['location'], date_from=event['date_from'], date_to=event['date_to'],
            logo_path=event['logo_path'], sport='boxing', organizer='', organizer_logo_path='',
            start_time=None, timezone='Europe/Berlin'))
        self.request('config/event', data=dict(event, schedule_published=True))
        shown = self.schedule()
        self.assertTrue(shown['published'])
        self.assertEqual([m['id'] for m in shown['matches']], ['bout-01', 'bout-02', 'bout-03'])
        self.assertGreater(shown['source']['revision'], hidden['source']['revision'])

    def test_planned_start_and_cancellation_keep_stable_order_and_roles(self):
        self.action('start-planned', status=409, match_id='bout-03')  # offene Paarung
        self.action('start-planned')
        live = self.live()
        self.assertEqual((live['status'], live['left']['role']['id'], live['right']['role']['id']),
                         ('live', 'red', 'blue'))
        self.action('start-planned', status=409, match_id='bout-02')
        self.request('config/matches/remove', status=409, match_id='bout-01')
        self.request('config/matches/remove', match_id='bout-02')
        self.assertEqual([(m['id'], m['order']) for m in self.schedule()['matches']],
                         [('bout-01', 1), ('bout-03', 3)])
        self.assertEqual(self.live()['match_id'], 'bout-01')
        self.request('config/matches', status=409, data=BOXING['matches'][1])
        report = self.client.post('/api/v1/csv/matches/preview', json=dict(
            event_id=self.state()['active_event_id'], selection_token=self.state()['selection_token'],
            content='id;date;time;play_area\nbout-02;2026-12-19;18:45;ring\n')).json()
        self.assertEqual(report['errors'][0]['message'], 'Die ID eines entfernten Spiels kann nicht wiederverwendet werden.')

    def test_order_comes_first_then_date_time_and_id(self):
        data = deepcopy(BOXING)
        data['matches'][0]['order'] = None
        data['matches'][2]['order'] = 1
        self.tearDown(); self.doCleanups(); self.setUp(data)
        self.assertEqual([m['id'] for m in self.schedule()['matches']], ['bout-03', 'bout-02', 'bout-01'])

    def test_private_values_stay_out_of_public_answers(self):
        public = json.dumps([self.schedule(), self.live()])
        for private in ('birth_date', '2004-03-02', '"age"'):
            self.assertNotIn(private, public)
        self.assertIn('2004-03-02', json.dumps(self.state()))
        # Alter freigeben: volle Jahre am ersten Veranstaltungstag, das Datum bleibt privat.
        profile = deepcopy(BOXING['event']['sport_profile'])
        for field in profile['fields']:
            if field['id'] in {'age', 'birth_date', 'birth_year'}:
                field['public'] = True
        self.request('config/sport-profile', data=dict(sport_profile=profile))
        schedule = self.schedule()
        bout = self.bout(schedule, 'bout-01')
        self.assertEqual(bout['participant_1']['fields']['age'], 22)
        self.assertEqual(bout['participant_2']['fields']['age'], 20)
        self.assertNotIn('2004-03-02', json.dumps(schedule))
        self.assertIn('age', [f['id'] for f in schedule['sport_profile']['fields']])
        self.assertNotIn('birth_date', [f['id'] for f in schedule['sport_profile']['fields']])
        self.assertNotIn('birth_year', [f['id'] for f in schedule['sport_profile']['fields']])

    def test_bout_counts_and_weight_follow_participants_in_both_public_apis(self):
        red, blue = deepcopy(BOXING['participants'][:2])
        red['fields'].update(total_bouts=7, wins=5, losses=2, draws=0, birth_year=2004, record='99-0-0')
        blue['fields'].update(total_bouts=0, record='99-0-0')
        for participant in (red, blue):
            self.request('config/participants', data=participant)
        bout = deepcopy(BOXING['matches'][0])
        bout['fields'].update(time_status='event_start_placeholder', gender_category='W')
        bout['participant_fields'][red['id']]['planned_weight'] = 75
        self.request('config/matches', data=bout)
        self.start(side_l=blue['id'], side_r=red['id'])
        scheduled = self.bout(self.schedule(), bout['id'])
        self.assertEqual((scheduled['time'], scheduled['time_confirmed']), (bout['time'], False))
        self.assertEqual(scheduled['fields']['gender_category'], 'W')
        self.assertNotIn('time_status', scheduled['fields'])
        self.assertNotIn('time_confirmed', self.bout(self.schedule(), 'bout-02'))
        live = self.live()
        for participant, side in (('participant_1', 'right'), ('participant_2', 'left')):
            self.assertEqual(scheduled[participant]['fields'], live[side]['fields'])
        full = live['right']['fields']
        self.assertEqual([full[k] for k in ('total_bouts', 'wins', 'losses', 'draws', 'record')], [7, 5, 2, 0, '5-2-0'])
        self.assertEqual((full['planned_weight'], full['weigh_in']), (75, 74.2))
        self.assertNotIn('birth_year', full)
        partial = live['left']['fields']
        self.assertEqual(partial['total_bouts'], 0)
        self.assertTrue({'wins', 'losses', 'draws', 'record', 'planned_weight'}.isdisjoint(partial))
        self.action('switch-sides')
        self.assertEqual(self.live()['left']['fields'], full)

    def test_mismatched_stats_are_flagged_and_can_be_corrected(self):
        participant = deepcopy(BOXING['participants'][0])
        participant['fields'].update(total_bouts=8, wins=5, losses=2, draws=0)
        pid = participant['id']
        data = deepcopy(BOXING)
        data['participants'][0] = participant
        preview = self.client.post('/api/v1/event-catalog/import/preview', json=dict(json_text=json.dumps(data))).json()
        self.assertEqual(preview['bout_record_warnings'], [dict(id=pid, name=participant['name'])])
        state = self.request('config/participants', data=participant)
        self.assertEqual(state['bout_record_warnings'], [pid])
        public = self.bout(self.schedule(), 'bout-01')['participant_1']['fields']
        self.assertEqual(public['total_bouts'], 8)
        self.assertNotIn('record', public)
        for invalid in (-1, 1.5, '7', True):
            self.request('config/participants', status=422, data=dict(
                participant, fields=dict(participant['fields'], total_bouts=invalid)))
        participant['fields']['total_bouts'] = 7
        state = self.request('config/participants', data=participant)
        self.assertEqual(state['bout_record_warnings'], [])
        self.assertEqual(self.bout(self.schedule(), 'bout-01')['participant_1']['fields']['record'], '5-2-0')

    def test_live_values_follow_the_participant_after_side_switch(self):
        self.start(side_l='ben-beispiel', side_r='alex-muster')
        live = self.live()
        self.assertEqual(live['order'], 1)
        self.assertEqual(live['fields']['weight_limit'], 75)
        self.assertEqual((live['left']['id'], live['left']['club'], live['left']['fields']['weigh_in'],
                          live['left']['role']['id']), ('ben-beispiel', 'SK Beispielov', 74.8, 'blue'))
        self.assertEqual(live['right']['fields']['stance'], 'orthodox')
        self.assertEqual([(o['role'], o['role_labels']['de']) for o in live['officials']],
                         [('referee', 'Ringrichter'), ('judge', 'Punktrichter')])
        self.assertEqual(live['officials'][1]['role_label_en'], 'Judge')
        self.action('switch-sides')
        switched = self.live()
        self.assertEqual(switched['left'], dict(live['right'], counters={}, counter_states={}))
        self.assertEqual(switched['right']['fields'], live['left']['fields'])
        self.assertIsNone(switched['result'])

    def test_result_is_confirmed_corrected_and_cleared_on_reopen(self):
        self.start()
        self.action('result', status=409, result=RESULT)
        for invalid in (dict(RESULT, winner_id='dana-test'), dict(RESULT, method='unknown'),
                        dict(RESULT, votes={'dana-test': 1}), dict(RESULT, end_period=4),
                        dict(winner_id=None, method=None), dict(RESULT, end_time=-1)):
            self.action('finish', status=422, result=invalid)
        self.assertEqual(self.live()['status'], 'live')
        self.action('finish', result=RESULT)
        live = self.live()
        self.assertEqual(live['result'], dict(
            winner_id='alex-muster', end_period=3, votes={'alex-muster': 4, 'ben-beispiel': 1},
            method=dict(id='points', labels={'de': 'Sieg nach Punkten (WP)', 'en': 'Win on points', 'cs': 'WP'})))
        self.assertEqual(self.bout(self.schedule(), 'bout-01')['result'], live['result'])
        self.action('result', result=dict(winner_id='ben-beispiel', method='rsc', end_period=2, end_time=95))
        corrected = self.live()['result']
        self.assertEqual((corrected['winner_id'], corrected['method']['id'], corrected['end_time']), ('ben-beispiel', 'rsc', 95))
        self.assertNotIn('votes', corrected)
        self.action('result', result=dict(winner_id=None, method='draw'))
        self.assertEqual(self.live()['result']['method']['labels']['cs'], 'N (remíza)')
        self.action('reopen')
        self.assertIsNone(self.live()['result'])
        self.assertIsNone(next(m for m in self.state()['matches'] if m['id'] == 'bout-01')['result'])
        # Spielende ohne Ergebnis bleibt möglich, etwa für Sportarten ohne Siegarten.
        self.action('finish')
        self.assertIsNone(self.live()['result'])
        types = [e['type'] for e in self.client.get('/api/v1/events').json()]
        self.assertIn('result_changed', types)

    def test_field_values_are_checked_against_the_profile(self):
        alex = deepcopy(BOXING['participants'][0])
        before = self.state()
        for fields in ({'height': '178'}, {'stance': 'left'}, {'birth_date': '2004-02-30'}, {'birth_date': '20040302'},
                       {'unknown': 'x'}, {'age': 22}, {'weigh_in': 74.2}, {'first_name': ''}, {'height': True}):
            self.request('config/participants', status=422, data=dict(alex, fields=fields))
        bout = deepcopy(BOXING['matches'][0])
        for changes in (dict(fields={'height': 178}), dict(participant_fields={'alex-muster': {'height': 178}}),
                        dict(participant_fields={'nobody': {'weigh_in': 70}}), dict(official_roles={'ref-1': 'timekeeper'}),
                        dict(official_roles={'unknown-ref': 'judge'}), dict(order=0)):
            self.request('config/matches', status=422, data=dict(bout, **changes))
        self.assertEqual(self.state()['revision'], before['revision'])
        # Ein Profil darf keine Definition entfernen, für die Werte gespeichert sind.
        profile = deepcopy(BOXING['event']['sport_profile'])
        profile['fields'] = [f for f in profile['fields'] if f['id'] != 'height']
        self.request('config/sport-profile', status=422, data=dict(sport_profile=profile))
        self.assertEqual(self.bout(self.schedule(), 'bout-01')['participant_1']['fields']['height'], 178)

    def test_clients_without_new_fields_keep_stored_values(self):
        alex = {k: v for k, v in BOXING['participants'][0].items() if k not in ('club', 'fields')}
        self.request('config/participants', data=dict(alex, name='Alex Muster-Neu'))
        bout = {k: v for k, v in BOXING['matches'][0].items()
                if k not in ('order', 'fields', 'participant_fields', 'official_roles')}
        self.request('config/matches', data=dict(bout, officials=['judge-1']))
        event = {k: v for k, v in BOXING['event'].items() if k not in ('schedule_published', 'timezone')}
        self.request('config/event', data=event)
        schedule = self.schedule()
        entry = self.bout(schedule, 'bout-01')
        self.assertTrue(schedule['published']); self.assertEqual(schedule['timezone'], 'Europe/Berlin')
        self.assertEqual((entry['order'], entry['fields']['rounds'], entry['participant_1']['fields']['weigh_in']), (1, 3, 74.2))
        self.assertEqual((entry['participant_1']['name'], entry['participant_1']['club']), ('Alex Muster-Neu', 'BC Musterstadt'))
        # Die Funktion entfernter Officials entfällt; die übrigen behalten ihre.
        self.assertEqual([(o['id'], o['role']) for o in entry['officials']], [('judge-1', 'judge')])

    def test_profiles_without_definitions_and_legacy_officials(self):
        data = deepcopy(BOXING)
        profile = data['event']['sport_profile']
        profile.update(fields=[], result_methods=[], official_roles=[])
        for participant in data['participants']:
            participant['fields'] = {}
        for match in data['matches']:
            match.update(fields={}, participant_fields={}, official_roles={})
        self.tearDown(); self.doCleanups(); self.setUp(data)
        self.start()
        live = self.live()
        self.assertEqual((live['fields'], live['left']['fields'], live['result']), ({}, {}, None))
        self.assertEqual([(o['role'], o['role_label_en'], o['role_labels']['de']) for o in live['officials']],
                         [('referee', 'Referee', 'Schiedsrichter')] * 2)
        self.assertEqual(live['sport_profile']['result_methods'], [])
        # Ohne Siegarten bleibt ein Ergebnis mit Sieger möglich; eine Siegart ist dann unbekannt.
        self.action('finish', status=422, result=dict(winner_id='alex-muster', method='points'))
        self.action('finish', result=dict(winner_id='alex-muster'))
        self.assertEqual(self.live()['result'], dict(winner_id='alex-muster', method=None, end_period=None))

    def test_schedule_is_public_and_read_only_with_login_enabled(self):
        with tempfile.TemporaryDirectory(dir=ARTIFACTS) as directory:
            root = Path(directory)
            with TestClient(create_app(data_dir=root / 'data', auth_config=AuthConfig(file=root / 'auth.yml'))) as client:
                self.assertEqual(client.get('/api/v1/schedule').status_code, 200)
                self.assertNotEqual(client.post('/api/v1/schedule').status_code, 200)
                self.assertEqual(client.get('/briefing').status_code, 200)
                self.assertNotEqual(client.post('/api/v1/config/matches/remove', json={}).status_code, 200)
                self.assertEqual(client.get('/api/v1/tournament').status_code, 503)


if __name__ == '__main__':
    unittest.main()
