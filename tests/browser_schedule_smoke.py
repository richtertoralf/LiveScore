"""Spielplan, Profilfelder und Ergebniserfassung (#29) über die Weboberfläche prüfen."""
import argparse
import asyncio
import os
from pathlib import Path
import socket
import subprocess
import sys
import tempfile
import time
from urllib.request import urlopen
from playwright.async_api import async_playwright, expect

ROOT = Path(__file__).resolve().parents[1]
ARTIFACTS = ROOT / '.test-artifacts'


async def run(executable):
    ARTIFACTS.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(dir=ARTIFACTS) as temporary:
        directory = Path(temporary)
        with socket.socket() as sock:
            sock.bind(('127.0.0.1', 0)); port = sock.getsockname()[1]
        url = f'http://127.0.0.1:{port}'
        config = directory / 'server.yml'
        config.write_text(f'bind_host: 127.0.0.1\nport: {port}\ndata_dir: data\nauth:\n  enabled: false\n')
        environment = dict(os.environ, TMPDIR=str(directory), XDG_CACHE_HOME=str(directory / 'cache'),
                           XDG_CONFIG_HOME=str(directory / 'config'))
        with (ARTIFACTS / 'browser-schedule-server.log').open('w') as log:
            process = subprocess.Popen([sys.executable, '-m', 'livescore', '--config', str(config)], cwd=ROOT,
                                       env=environment, stdout=log, stderr=log)
            try:
                for _ in range(100):
                    try:
                        with urlopen(url + '/api/version', timeout=.2): break
                    except OSError: time.sleep(.05)
                else: raise RuntimeError('Server timeout')
                async with async_playwright() as p:
                    browser = await p.chromium.launch(headless=True, env=environment,
                                                      **({'executable_path': executable} if executable else {}))
                    admin = await (await browser.new_context(viewport={'width': 900, 'height': 1000})).new_page()
                    operator = await (await browser.new_context(viewport={'width': 390, 'height': 900})).new_page()
                    errors = []
                    for page in (admin, operator): page.on('pageerror', lambda error: errors.append(str(error)))

                    async def click(page, selector):
                        item = page.locator(selector); await expect(item).to_be_enabled(); await item.click()

                    async def get(path):
                        return await (await admin.request.get(url + path)).json()

                    def bout(schedule, match_id='bout-01'):
                        return next(m for m in schedule['matches'] if m['id'] == match_id)

                    # Synthetische Boxveranstaltung importieren und auswählen.
                    await admin.goto(url + '/events'); await admin.locator('#json-import summary').click()
                    await admin.locator('#import-file').set_input_files(ROOT / 'examples/boxen-beispiel-2026.json')
                    await click(admin, '[data-action=confirm-import]'); await click(admin, '[data-action=select-event]')
                    schedule = await get('/api/v1/schedule')
                    assert schedule['published'] and len(schedule['matches']) == 3, schedule

                    # Konfiguration: Verein, Profilfelder, Kampfnummer, Wiegegewicht und Funktionen.
                    await admin.goto(url + '/config')
                    await expect(admin.locator('[name=schedule_published]')).to_be_checked()
                    await expect(admin.locator('[name=timezone]')).to_have_value('Europe/Berlin')
                    await admin.locator('[data-edit=participants][data-id=alex-muster]').click()
                    form = admin.locator('form[data-kind=participants]')
                    await expect(form.locator('[name=club]')).to_have_value('BC Musterstadt')
                    await expect(form.locator('[name="field:age"]')).to_have_count(0)
                    await expect(form.locator('[name="field:stance"]')).to_have_value('orthodox')
                    await form.locator('[name="field:reach"]').fill('183')
                    await form.locator('[name="field:record"]').fill('12-3-1')
                    await form.locator('button[type=submit]').click()
                    await expect(admin.locator('#message')).to_have_text('Saved.')
                    alex = bout(await get('/api/v1/schedule'))['participant_1']
                    assert alex['fields']['reach'] == 183 and alex['fields']['record'] == '12-3-1', alex
                    assert alex['fields']['height'] == 178 and alex['club'] == 'BC Musterstadt', alex
                    await admin.locator('[data-edit=participants][data-id=alex-muster]').click()
                    for field, value in {'total_bouts': '8', 'wins': '5', 'losses': '2', 'draws': '0'}.items():
                        await form.locator(f'[name="field:{field}"]').fill(value)
                    await click(admin, 'form[data-kind=participants] button[type=submit]')
                    await expect(form.locator('.security-warning')).to_contain_text('Total bouts does not match')
                    await form.locator('[name="field:total_bouts"]').fill('7')
                    await click(admin, 'form[data-kind=participants] button[type=submit]')
                    await expect(form.locator('.security-warning')).to_have_count(0)
                    alex = bout(await get('/api/v1/schedule'))['participant_1']
                    assert (alex['fields']['record'], alex['fields']['draws']) == ('5-2-0', 0), alex

                    await admin.locator('[data-edit=matches][data-id=bout-01]').click()
                    form = admin.locator('form[data-kind=matches]')
                    await expect(form.locator('[name=order]')).to_have_value('1')
                    await expect(form.locator('[name="participant_field:1:weigh_in"]')).to_have_value('74.2')
                    await expect(form.locator('[name=official_role_1]')).to_have_value('judge')
                    await form.locator('[name="participant_field:2:weigh_in"]').fill('74.6')
                    await form.locator('[name="field:age_class"]').fill('Elite')
                    await form.locator('button[type=submit]').click()
                    await expect(admin.locator('#message')).to_have_text('Saved.')
                    entry = bout(await get('/api/v1/schedule'))
                    assert entry['participant_2']['fields']['weigh_in'] == 74.6, entry
                    assert entry['fields']['age_class'] == 'Elite' and entry['order'] == 1, entry
                    assert [o['role'] for o in entry['officials']] == ['referee', 'judge'], entry

                    # Ersatz übernimmt keine Gewichte, ein Eckentausch behält sie pro Person.
                    await admin.locator('[data-edit=matches][data-id=bout-01]').click()
                    await form.locator('[name=participant_1]').select_option('dana-test')
                    await expect(form.locator('[name="participant_field:1:weigh_in"]')).to_have_value('')
                    await form.locator('[name=participant_1]').select_option('ben-beispiel')
                    await form.locator('[name=participant_2]').select_option('alex-muster')
                    await expect(form.locator('[name="participant_field:1:weigh_in"]')).to_have_value('74.6')
                    await expect(form.locator('[name="participant_field:2:weigh_in"]')).to_have_value('74.2')
                    await admin.locator('[data-edit=matches][data-id=bout-02]').click()
                    await form.locator('[name=order]').fill('4')
                    await form.locator('[name="field:time_status"]').fill('event_start_placeholder')
                    await form.locator('[name=participant_1]').select_option('alex-muster')
                    await form.locator('[name="participant_field:1:planned_weight"]').fill('65')
                    await expect(form.locator('[name="participant_field:1:weigh_in"]')).to_have_value('')
                    await click(admin, 'form[data-kind=matches] button[type=submit]')
                    await expect(admin.locator('#list-matches button').last).to_have_attribute('data-id', 'bout-02')
                    entry = bout(await get('/api/v1/schedule'), 'bout-02')
                    assert entry['time_confirmed'] is False
                    assert entry['participant_1']['fields']['planned_weight'] == 65
                    assert 'weigh_in' not in entry['participant_1']['fields']

                    # Profil: Alter für diese Veranstaltung freigeben; das Geburtsdatum bleibt privat.
                    card = admin.locator('[data-field-id=age]')
                    await card.locator('[name=public]').check()
                    await click(admin, '#profile-apply')
                    await expect(admin.locator('#message')).to_contain_text('Sport profile saved')
                    alex = bout(await get('/api/v1/schedule'))['participant_1']
                    assert alex['fields']['age'] == 22 and 'birth_date' not in alex['fields'], alex
                    state = await get('/api/v1/tournament')
                    assert 'birth_date' in [f['id'] for f in state['event']['sport_profile']['fields']], state

                    # Bedienung am Handy: Kampf beenden und Ergebnis bestätigen, danach korrigieren.
                    await operator.goto(url + '/')
                    await expect(operator.locator('.match-item').last).to_have_attribute('data-id', 'bout-02')
                    await expect(operator.locator('.match-item[data-id=bout-02] small')).to_have_text('#4 · 2026-12-19 · Ring')
                    await click(operator, '[data-action=select][data-id=bout-01]')
                    await click(operator, '[data-action=prepare]'); await click(operator, '[data-action=start]')
                    # Entscheidung steht beim Schlussgong noch nicht fest: Spiel endet ohne Ergebnis.
                    await click(operator, '[data-action=finish-dialog]')
                    await expect(operator.locator('#result-method option')).to_have_count(9)
                    await click(operator, '#finish-confirm')
                    await expect(operator.locator('[data-action=result-dialog]')).to_have_text('Enter result')
                    live = await get('/api/v1/live')
                    assert live['status'] == 'finished' and live['result'] is None, live
                    await click(operator, '[data-action=result-dialog]')
                    await operator.locator('#result-winner').select_option('alex-muster')
                    await operator.locator('#result-method').select_option('points')
                    await operator.locator('#result-votes-0').fill('4'); await operator.locator('#result-votes-1').fill('1')
                    await click(operator, '#finish-confirm')
                    await expect(operator.locator('#confirmed-result')).to_contain_text('Win on points')
                    result = (await get('/api/v1/live'))['result']
                    assert result['winner_id'] == 'alex-muster' and result['votes'] == {'alex-muster': 4, 'ben-beispiel': 1}, result
                    assert result['end_period'] == 1 and 'end_time' not in result, result
                    await click(operator, '[data-action=result-dialog]')
                    await expect(operator.locator('#result-method')).to_have_value('points')
                    await operator.locator('#result-winner').select_option('ben-beispiel')
                    await operator.locator('#result-method').select_option('rsc')
                    await operator.locator('#result-time').fill('1:35')
                    await operator.locator('#result-votes-0').fill(''); await operator.locator('#result-votes-1').fill('')
                    await click(operator, '#finish-confirm')
                    await expect(operator.locator('#confirmed-result')).to_contain_text('Referee stops contest')
                    result = bout(await get('/api/v1/schedule'))['result']
                    assert (result['winner_id'], result['method']['id'], result['end_time']) == ('ben-beispiel', 'rsc', 95), result
                    assert 'votes' not in result, result
                    # Ohne Sieger und Siegart wird nichts gesendet.
                    await click(operator, '[data-action=result-dialog]')
                    await operator.locator('#result-winner').select_option('')
                    await operator.locator('#result-method').select_option('')
                    await click(operator, '#finish-confirm')
                    await expect(operator.locator('#message')).to_have_text('Please enter a winner or a method of victory.')
                    await expect(operator.locator('#finish-dialog')).to_be_visible()
                    await click(operator, '#finish-cancel')
                    assert not errors, errors
                    await browser.close()
                    print('PASS: imported boxing example; club, profile fields, bout number, weigh-in and official roles '
                          'edited in /config; age released in the event profile; finish without decision, result entered and corrected '
                          'on a 390 px screen; public schedule and live answers checked.')
            finally:
                if process.poll() is None: process.terminate(); process.wait(timeout=10)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(); parser.add_argument('--chromium')
    asyncio.run(run(parser.parse_args().chromium))
