"""#64: Eine ganze Veranstaltung ausschließlich mit dem Bedienerkonto vorbereiten und durchführen.

Leerer Bestand; Anmeldung nur als Bediener. Vorbereitete Veranstaltung als neue aus JSON importieren,
neue Veranstaltung mit Boxprofil anlegen, Arbeitsmappe einlesen; Veranstaltung mit älterer Profilkopie:
Importfehler über Schritt 1 selbst beheben. Paarung und Gewicht korrigieren, Kämpfe mit Runden und
Ergebnis bedienen, exportieren. Profilpflege, Ersetzen, Zurücksetzen und Benutzerverwaltung bleiben gesperrt.
Eine zweite Sportart wird angelegt und ihr Profil gewechselt. Daten sind synthetisch.
"""
import argparse
import asyncio
import json
import os
import re
from pathlib import Path
import socket
import subprocess
import sys
import tempfile
import time
from urllib.request import urlopen

from playwright.async_api import async_playwright, expect
import yaml

ROOT = Path(__file__).resolve().parents[1]
ARTIFACTS = ROOT / '.test-artifacts'
sys.path.insert(0, str(ROOT))
from livescore.auth import hash_password  # noqa: E402
PASSWORD = 'Local test password 2026!'
BOUTS = 6


def card(path, name, empty_profile=False):
    """Synthetischer Kampfabend aus dem Boxbeispiel; auf Wunsch mit älterer Profilkopie ohne Zusatzfelder."""
    event = json.loads((ROOT / 'examples/boxen-beispiel-2026.json').read_text(encoding='utf-8'))
    event['event'].update(name=name, location='Probehalle', schedule_published=False)
    if empty_profile:
        # Kopie aus 0.4.0: ohne Zusatzfelder und ohne match_term, also noch „Spiel“.
        event['event']['sport_profile'].update(fields=[], result_methods=[], official_roles=[])
        event['event']['sport_profile'].pop('match_term')
    event.update(participants=[], matches=[], active_match_id=None, events=[])
    if empty_profile:
        event.update(referees=[], play_areas=[])
        path.write_text(json.dumps(event), encoding='utf-8')
        return
    for number in range(1, BOUTS + 1):
        red, blue = f'test-red-{number}', f'test-blue-{number}'
        event['participants'].extend([
            dict(id=red, name=f'Test Rot {number}', club='Testverein Rot',
                 fields=dict(total_bouts=4, wins=3, losses=1, draws=0)),
            dict(id=blue, name=f'Test Blau {number}', club='Testverein Blau', fields=dict(total_bouts=0)),
        ])
        event['matches'].append(dict(
            id=f'test-bout-{number}', order=number, date='2026-12-19', time='19:00', play_area_id='ring',
            participant_1=red, participant_2=blue, fields=dict(time_status='event_start_placeholder'),
            participant_fields={red: dict(planned_weight=62.5), blue: dict(planned_weight=63.5)}))
    path.write_text(json.dumps(event), encoding='utf-8')


async def flow(page, url, directory, click, api):
    # Leerer Bestand: Der Bediener legt alles selbst an.
    await page.goto(url + '/events')
    await expect(page.locator('#catalog-list')).to_contain_text('No saved events yet.')
    await expect(page.locator('#new-event > summary .lock')).to_have_count(0)

    # 1. Vorbereitete Veranstaltung als neue aus JSON importieren; daraus die Arbeitsmappe holen.
    template = directory / 'vorlage.json'
    card(template, 'Vorlage Kampfabend')
    await page.locator('#json-import summary').click()
    await page.locator('#import-file').set_input_files(template)
    await expect(page.locator('#import-preview')).to_contain_text(f'{2 * BOUTS} Participants')
    await expect(page.locator('[data-action=replace-import]')).to_have_count(0)
    await click(page, '[data-action=confirm-import]')
    await click(page, '[data-action=select-event][data-id=vorlage]')
    await expect(page.locator('#active-event-name')).to_have_text('Vorlage Kampfabend')
    workbook = directory / 'mappe.xlsx'
    workbook.write_bytes(await (await page.request.get(url + '/api/v1/xlsx?language=de')).body())

    # 2. Neue Veranstaltung mit dem vorhandenen Boxprofil anlegen und die Arbeitsmappe einlesen.
    await page.locator('#new-event > summary').click()
    await page.locator('#new-profile').select_option(label='Boxing')
    await page.locator('#new-name').fill('Operator Cup')
    await page.locator('#new-from').fill('2026-12-19'); await page.locator('#new-to').fill('2026-12-19')
    await click(page, '#create-event button[type=submit]')
    await expect(page.locator('#catalog-list article')).to_have_count(2)
    created = next(item['id'] for item in (await api('/api/v1/event-catalog'))['items'] if item['event']['name'] == 'Operator Cup')
    await click(page, f'[data-action=select-event][data-id="{created}"]')
    await page.locator(f'[data-event-id="{created}"] a[href="/config"]').click()
    await expect(page.locator('#state-profile')).to_contain_text('Boxing')
    await expect(page.locator('#profile-quick .state--warn')).to_have_count(0)
    await page.locator('#xlsx-file').set_input_files(workbook)
    await expect(page.locator('#csv-preview')).to_contain_text(f'{2 * BOUTS} new · 0 changed · 0 unchanged')
    await click(page, '[data-action=csv-confirm]')
    await expect(page.locator('#message')).to_contain_text('Import applied.')
    state = await api('/api/v1/tournament')
    assert (len(state['participants']), len(state['matches'])) == (2 * BOUTS, BOUTS)

    # 3. Veranstaltung mit älterer Profilkopie (wie in Döbeln): Der Bediener behebt den Importfehler selbst.
    old = directory / 'alt.json'
    card(old, 'Alte Kopie', empty_profile=True)
    await page.goto(url + '/events')
    await page.locator('#json-import summary').click()
    await page.locator('#import-file').set_input_files(old)
    await click(page, '[data-action=confirm-import]')
    await click(page, '[data-action=select-event][data-id=alt]')
    await expect(page.locator('#active-event-name')).to_have_text('Alte Kopie')
    await page.goto(url + '/config')
    await page.locator('#xlsx-file').set_input_files(workbook)
    preview = page.locator('#csv-preview')
    await expect(preview).to_contain_text('The file contains errors. Nothing was imported.')
    await expect(preview).to_contain_text('Remedy: the file matches a different or newer sport profile.')
    await preview.locator('a[href="#step-profile"]').click()
    await expect(page.locator('#profile-quick .state--warn')).to_contain_text('25 instead of 0 additional fields')
    await expect(page.locator('#profile-choice')).to_have_value('standard-boxing')
    await click(page, '[data-action=profile-quick]')
    await expect(page.locator('#message')).to_contain_text('Sport profile applied: Boxing')
    await expect(page.locator('#profile-quick .state--warn')).to_have_count(0)
    await page.locator('#xlsx-file').set_input_files(workbook)
    await expect(preview).to_contain_text(f'{2 * BOUTS} new · 0 changed · 0 unchanged')
    await expect(page.locator('[data-action=csv-confirm]')).to_be_in_viewport()
    await click(page, '[data-action=csv-confirm]')
    await expect(page.locator('#message')).to_contain_text('Import applied.')
    state = await api('/api/v1/tournament')
    assert (len(state['participants']), len(state['matches'])) == (2 * BOUTS, BOUTS)
    assert len(state['event']['sport_profile']['fields']) == 25

    # 4. Liste prüfen, Paarung und Gewicht korrigieren.
    await expect(page.locator('#state-participants')).to_contain_text(f'{2 * BOUTS}')
    await page.locator('[data-edit=matches][data-id=test-bout-2]').click()
    form = page.locator('form[data-kind=matches]')
    await form.locator('[name=participant_2]').select_option('test-blue-3')
    await form.locator('[name="participant_field:2:weigh_in"]').fill('64.1')
    await click(page, 'form[data-kind=matches] button[type=submit]')
    await expect(page.locator('#message')).to_have_text('Saved.')
    bout = next(m for m in (await api('/api/v1/tournament'))['matches'] if m['id'] == 'test-bout-2')
    assert bout['participant_2'] == 'test-blue-3' and bout['participant_fields']['test-blue-3']['weigh_in'] == 64.1, bout

    # Schritt 8: Es fehlt nur die Freigabe; ein Klick gibt den Kampfplan frei, danach führt „Zur Bedienung“ weiter.
    ready = page.locator('#state-ready')
    await expect(ready.locator('.state--warn')).to_have_text(
        ['The schedule is not public yet: the commentator view and graphics show it only after publishing.'])
    await expect(page.locator('#to-live')).not_to_have_class(re.compile(r'\bprimary\b'))
    await click(page, '#publish-schedule')
    await expect(ready.locator('.state--normal')).to_have_text(f'Ready · {BOUTS} bouts · {2 * BOUTS} participants · Schedule published.')
    await expect(page.locator('#publish-schedule')).to_be_hidden()
    await expect(page.locator('#to-live')).to_have_class(re.compile(r'\bprimary\b'))
    assert (await api('/api/v1/schedule'))['published'] is True
    await page.evaluate("localStorage.setItem('livescore-language', 'de')"); await page.reload()
    await expect(ready.locator('.state--normal')).to_have_text(f'Bereit · {BOUTS} Kämpfe · {2 * BOUTS} Teilnehmer · Kampfplan öffentlich freigegeben.')
    await page.locator('#step-ready').scroll_into_view_if_needed()
    await page.screenshot(path=ARTIFACTS / 'operator-ready-de.png')
    await page.evaluate("localStorage.setItem('livescore-language', 'en')"); await page.reload()
    await expect(page.locator('#connection')).to_contain_text('Connected')

    # Profilpflege bleibt beim Admin: sichtbar, gesperrt mit Grund; der Server lehnt ab.
    await expect(page.locator('#profile-editor')).to_have_count(0)
    await expect(page.locator('#profile-management .lock')).to_have_text('admin only')
    for route in ('sport-profiles/save', 'sport-profiles/delete', 'event-catalog/replace', 'event-catalog/reset'):
        response = await page.request.post(url + '/api/v1/' + route, data='{}', headers=await csrf(page, url))
        assert response.status == 403, (route, response.status)
    assert (await page.request.get(url + '/users')).status == 403

    # 5. Bedienung: zwei Kämpfe mit Runden und Ergebnis.
    await page.goto(url + '/')
    for number in (1, 2):
        await click(page, f'#next-match [data-action=start-planned][data-id="test-bout-{number}"]')
        await expect(page.locator('#name-L')).to_have_text(f'Test Rot {number}')
        # Nach „Übernehmen“ sagt die Bedienung „Kampf“ (match_term bout), auch auf Deutsch.
        await expect(page.locator('[data-action=finish-dialog]')).to_have_text('Finish bout')
        if number == 1:
            await page.evaluate("localStorage.setItem('livescore-language', 'de')"); await page.reload()
            await expect(page.locator('[data-action=finish-dialog]')).to_have_text('Kampf Ende')
            await expect(page.locator('#live')).to_contain_text('Kampf zurücksetzen / Paarung korrigieren')
            await page.evaluate("localStorage.setItem('livescore-language', 'en')"); await page.reload()
            await expect(page.locator('#connection')).to_contain_text('Connected')
        if number == 2:
            await expect(page.locator('#name-R')).to_have_text('Test Blau 3')
            await expect(page.locator('#live')).to_contain_text('Official weight 64.1 kg')
        for period in (2, 3):
            await click(page, '[data-action=intermission]')
            await click(page, '[data-action=period-dialog]')
            await click(page, '#period-confirm')
            await expect(page.locator('#period-label')).to_contain_text(f'Round {period}')
        await click(page, '[data-action=finish-dialog]')
        await page.locator('#result-winner').select_option(f'test-red-{number}')
        await page.locator('#result-method').select_option('points')
        await click(page, '#finish-confirm')
        await expect(page.locator('#confirmed-result')).to_contain_text(f'Test Rot {number}')

    # 6. Daten exportieren.
    await page.goto(url + '/events')
    async with page.expect_download() as exported:
        await page.locator('[data-event-id="alt"] a[download]').click()
    target = directory / 'export.json'
    await (await exported.value).save_as(target)
    data = json.loads(target.read_text(encoding='utf-8'))
    finished = [m for m in data['matches'] if m['status'] == 'finished']
    assert [m['id'] for m in finished] == ['test-bout-1', 'test-bout-2'] and all(m['result'] for m in finished), finished
    # Ersetzen und Zurücksetzen ganzer Bestände bleiben dem Admin.
    await expect(page.locator('[data-action=reset-event]')).to_have_count(0)
    await expect(page.locator('#catalog-list .lock').first).to_have_text('admin only')

    # 7. Zweite Sportart: anlegen und vor dem ersten Spiel das Profil wechseln.
    await page.locator('#new-event > summary').click()
    await page.locator('#new-profile').select_option(label='Football')
    await page.locator('#new-name').fill('Hallencup')
    await page.locator('#new-from').fill('2026-12-20'); await page.locator('#new-to').fill('2026-12-20')
    await click(page, '#create-event button[type=submit]')
    await expect(page.locator('#catalog-list article')).to_have_count(4)
    created = next(item['id'] for item in (await api('/api/v1/event-catalog'))['items'] if item['event']['name'] == 'Hallencup')
    await click(page, f'[data-action=select-event][data-id="{created}"]')
    await page.goto(url + '/config')
    await expect(page.locator('#state-profile')).to_contain_text('Football')
    await page.locator('#profile-choice').select_option(label='Handball')
    await click(page, '[data-action=profile-quick]')
    await expect(page.locator('#message')).to_contain_text('Sport profile applied: Handball')
    assert (await api('/api/v1/tournament'))['event']['sport_profile']['sport'] == 'handball'


async def csrf(page, url):
    return {'X-CSRF-Token': (await (await page.request.get(url + '/api/auth/session')).json())['csrf_token'],
            'Content-Type': 'application/json'}


async def run(executable):
    ARTIFACTS.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(dir=ARTIFACTS) as temporary:
        directory = Path(temporary)
        with socket.socket() as sock:
            sock.bind(('127.0.0.1', 0)); port = sock.getsockname()[1]
        url = f'http://127.0.0.1:{port}'
        config = directory / 'server.yml'
        config.write_text(f'bind_host: 127.0.0.1\nport: {port}\ndata_dir: data\nauth:\n  enabled: true\n  file: auth.yml\n')
        (directory / 'auth.yml').write_text(yaml.safe_dump(dict(users={
            name: dict(role=name, password_hash=hash_password(PASSWORD), default_password=False) for name in ('admin', 'operator')})))
        environment = dict(os.environ, TMPDIR=str(directory), XDG_CACHE_HOME=str(directory / 'cache'),
                           XDG_CONFIG_HOME=str(directory / 'config'))
        with (ARTIFACTS / 'browser-operator-server.log').open('w') as log:
            process = subprocess.Popen([sys.executable, '-m', 'livescore', '--config', str(config)], cwd=ROOT,
                                       env=environment, stdout=log, stderr=log)
            try:
                for _ in range(150):
                    try:
                        with urlopen(url + '/api/auth/session', timeout=.2): break
                    except OSError: time.sleep(.05)
                else: raise RuntimeError('Server timeout')
                async with async_playwright() as p:
                    browser = await p.chromium.launch(headless=True, env=environment,
                                                      **({'executable_path': executable} if executable else {}))
                    page = await (await browser.new_context(viewport={'width': 1280, 'height': 800}, has_touch=True)).new_page()
                    errors = []
                    page.on('pageerror', lambda error: errors.append(str(error)))

                    async def click(page, selector):
                        item = page.locator(selector); await expect(item).to_be_enabled(); await item.click()

                    async def api(path):
                        return await (await page.request.get(url + path)).json()

                    await page.goto(url + '/login')
                    await page.locator('#username').fill('operator')
                    await page.locator('#password').fill(PASSWORD)
                    await page.locator('#login-form button').click()
                    await expect(page.locator('#connection')).to_contain_text('Connected')
                    assert (await api('/api/auth/session'))['username'] == 'operator'
                    try:
                        await flow(page, url, directory, click, api)
                    finally:
                        await page.screenshot(path=ARTIFACTS / 'browser-operator.png', full_page=True)
                    assert not errors, errors
                    await browser.close()
            finally:
                process.terminate(); process.wait(timeout=10)
    print('PASS: operator account only: empty catalog, JSON import as new event, new boxing event with workbook, '
          'older profile copy fixed in step 1 and workbook re-read, pairing and weight corrected, two bouts with rounds '
          'and results, export; profile maintenance, replace, reset and user admin refused; second sport created and switched.')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(); parser.add_argument('--chromium')
    asyncio.run(run(parser.parse_args().chromium))
