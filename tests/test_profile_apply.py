"""#61: Profilübernahme ohne Datenverlust, Kampfstatistik mit 0 und fehlend, Schutz privater Daten.

Seit #64 übernehmen auch Bediener Bibliotheksprofile. Unverträgliche Profile ändern nichts; eine Übernahme
durch den Bediener macht kein privates Feld öffentlich und ist während eines Kampfes gesperrt."""
import base64
from copy import deepcopy
import json
from pathlib import Path
import tempfile
import unittest
from uuid import uuid4

from fastapi.testclient import TestClient
import yaml

from livescore.app import create_app
from livescore.auth import AuthConfig, hash_password

ROOT = Path(__file__).resolve().parents[1]
STATS = ('total_bouts', 'wins', 'losses', 'draws')
PASSWORD = 'Safe test password 2026!'


class ProfileApplyData(unittest.TestCase):
    def client(self, temp, mutate=lambda event: None):
        event = json.loads((ROOT/'examples/boxen-beispiel-2026.json').read_text(encoding='utf-8'))
        mutate(event)
        root = Path(temp); (root/'events').mkdir()
        (root/'events/box.json').write_text(json.dumps(event), encoding='utf-8')
        client = TestClient(create_app(data_dir=root, auth_config=AuthConfig(enabled=False)))
        client.__enter__()
        self.addCleanup(client.__exit__, None, None, None)
        s = client.get('/api/v1/tournament').json()
        client.post('/api/v1/event-catalog/select', json=dict(request_id=str(uuid4()), catalog_session=s['stream_id'],
                    selection_token=s['selection_token'], event_id='box')).raise_for_status()
        return client

    def apply(self, client, profile):
        s = client.get('/api/v1/tournament').json()
        return client.post('/api/v1/config/sport-profile', json=dict(request_id=str(uuid4()), event_id='box',
                           selection_token=s['selection_token'], expected_revision=s['revision'], data=dict(sport_profile=profile)))

    def test_profile_change_conflicting_with_stored_values_changes_nothing(self):
        def finished(event):
            m = event['matches'][0]; p1, p2 = m['participant_1'], m['participant_2']
            m.update(status='finished', side_l=p1, side_r=p2, scores={p1: 0, p2: 0}, result=dict(winner_id=p1, method='points'))
        with tempfile.TemporaryDirectory(dir=ROOT/'.test-artifacts') as temp:
            client = self.client(temp, finished)
            before = client.get('/api/v1/tournament').json(); profile = before['event']['sport_profile']
            variants = []
            p = deepcopy(profile); p['fields'] = [f for f in p['fields'] if f['id'] != 'weigh_in']; variants.append(p)
            p = deepcopy(profile); next(f for f in p['fields'] if f['id'] == 'height')['type'] = 'text'; variants.append(p)
            p = deepcopy(profile); f = next(f for f in p['fields'] if f['id'] == 'stance'); f['options'] = f['options'][1:]; variants.append(p)
            p = deepcopy(profile); p['result_methods'] = [m for m in p['result_methods'] if m['id'] != 'points']; variants.append(p)
            p = deepcopy(profile); p['official_roles'] = []; variants.append(p)
            for variant in variants:
                self.assertEqual(self.apply(client, variant).status_code, 422)
            after = client.get('/api/v1/tournament').json()
            self.assertEqual((after['revision'], after['event'], after['participants'], after['matches']),
                             (before['revision'], before['event'], before['participants'], before['matches']))

    def test_bout_counts_keep_zero_and_missing_through_apply_workbook_csv_and_json(self):
        def counts(event):
            event['participants'][0]['fields'].update(total_bouts=0, wins=0, losses=0, draws=0)
            event['participants'][1]['fields'].update(total_bouts=4, wins=3)
        with tempfile.TemporaryDirectory(dir=ROOT/'.test-artifacts') as temp:
            client = self.client(temp, counts)
            stats = lambda: {p['id']: {k: p['fields'][k] for k in STATS if k in p['fields']} for p in client.get('/api/v1/tournament').json()['participants']}
            before = stats()
            standard = next(e for e in client.get('/api/v1/sport-profiles').json()['profiles'] if e['id'] == 'standard-boxing')['profile']
            self.assertEqual(self.apply(client, standard).status_code, 200)
            self.assertEqual(stats(), before)
            s = client.get('/api/v1/tournament').json()
            book = base64.b64encode(client.get('/api/v1/xlsx').content).decode()
            sheets = client.post('/api/v1/xlsx/preview', json=dict(event_id='box', selection_token=s['selection_token'], content=book)).json()['sheets']
            self.assertTrue(all(not sheet['created'] and not sheet['changed'] for sheet in sheets))
            csv = client.get('/api/v1/csv/participants').text
            report = client.post('/api/v1/csv/participants/preview', json=dict(event_id='box', selection_token=s['selection_token'], content=csv)).json()
            self.assertEqual((report['created'], report['changed']), ([], []))
            exported = client.get('/api/v1/event-catalog/box/export').json()
            self.assertEqual({p['id']: {k: p['fields'][k] for k in STATS if k in p['fields']} for p in exported['participants']}, before)

    def test_birth_data_and_time_status_stay_private_even_if_flagged_public(self):
        with tempfile.TemporaryDirectory(dir=ROOT/'.test-artifacts') as temp:
            client = self.client(temp, lambda event: event['event'].update(schedule_published=True))
            profile = client.get('/api/v1/tournament').json()['event']['sport_profile']
            for field in profile['fields']:
                if field['id'] in ('birth_date', 'birth_year', 'time_status'):
                    field['public'] = True
            self.assertEqual(self.apply(client, profile).status_code, 200)
            schedule = client.get('/api/v1/schedule').json()
            text = json.dumps([schedule['sport_profile']['fields'], schedule['matches']])
            for hidden in ('birth_date', 'birth_year', 'time_status'):
                self.assertNotIn(hidden, text)

    def operator(self, temp, mutate=lambda event: None):
        """Veranstaltung „box“ mit Anmeldung; angemeldet als Bediener."""
        root = Path(temp); (root/'events').mkdir()
        event = json.loads((ROOT/'examples/boxen-beispiel-2026.json').read_text(encoding='utf-8'))
        event['event']['schedule_published'] = True
        mutate(event)
        (root/'events/box.json').write_text(json.dumps(event), encoding='utf-8')
        (root/'auth.yml').write_text(yaml.safe_dump(dict(users={n: dict(role=n, password_hash=hash_password(PASSWORD), default_password=False) for n in ('admin', 'operator')})))
        client = TestClient(create_app(data_dir=root, auth_config=AuthConfig(file=root/'auth.yml')))
        client.__enter__()
        self.addCleanup(client.__exit__, None, None, None)
        csrf = client.get('/api/auth/session').json()['csrf_token']
        client.post('/login', json=dict(username='operator', password=PASSWORD), headers={'X-CSRF-Token': csrf}).raise_for_status()
        client.headers['X-CSRF-Token'] = client.get('/api/auth/session').json()['csrf_token']
        s = client.get('/api/v1/tournament').json()
        client.post('/api/v1/event-catalog/select', json=dict(request_id=str(uuid4()), catalog_session=s['stream_id'], selection_token=s['selection_token'], event_id='box')).raise_for_status()
        standard = next(e for e in client.get('/api/v1/sport-profiles').json()['profiles'] if e['id'] == 'standard-boxing')['profile']
        return client, standard

    def test_operator_reapply_keeps_event_private_fields_private(self):
        def private(event):
            for field in event['event']['sport_profile']['fields']:
                if field['id'] in ('weigh_in', 'height'): field['public'] = False
        with tempfile.TemporaryDirectory(dir=ROOT/'.test-artifacts') as temp:
            client, standard = self.operator(temp, private)
            self.assertTrue(all(f['public'] for f in standard['fields'] if f['id'] in ('weigh_in', 'height')))
            self.assertEqual(self.apply(client, standard).status_code, 200)
            public = [f['id'] for f in client.get('/api/v1/schedule').json()['sport_profile']['fields']]
            self.assertNotIn('weigh_in', public); self.assertNotIn('height', public)

    def test_operator_cannot_change_profile_during_a_bout(self):
        with tempfile.TemporaryDirectory(dir=ROOT/'.test-artifacts') as temp:
            client, standard = self.operator(temp)
            s = client.get('/api/v1/tournament').json()
            match = s['matches'][0]
            sides = dict(participant_1=match['participant_1'], participant_2=match['participant_2'],
                         side_l=match['participant_1'], side_r=match['participant_2'])
            for action, fields in (('select', {}), ('prepare', sides)):
                s = client.get('/api/v1/tournament').json()
                client.post(f'/api/v1/live/{action}', json=dict(request_id=str(uuid4()), match_id=match['id'], expected_revision=s['revision'],
                            selection_token=s['selection_token'], event_id='box', **fields)).raise_for_status()
            before = client.get('/api/v1/tournament').json()
            self.assertEqual(self.apply(client, standard).status_code, 409)
            self.assertEqual(client.get('/api/v1/tournament').json()['revision'], before['revision'])


if __name__ == '__main__':
    unittest.main()
