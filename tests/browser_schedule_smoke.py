"""Spielplan, Profilfelder und Ergebniserfassung (#29) über die Weboberfläche prüfen."""
import argparse
import asyncio
import json
import os
from pathlib import Path
import socket
import subprocess
import sys
import tempfile
import time
from urllib.request import urlopen
import openpyxl
from playwright.async_api import async_playwright, expect

ROOT = Path(__file__).resolve().parents[1]
ARTIFACTS = ROOT / '.test-artifacts'


def full_card(path):
    event = json.loads((ROOT / 'examples/boxen-beispiel-2026.json').read_text(encoding='utf-8'))
    event['event'].update(name='Synthetischer Kampfabend', location='Probehalle', schedule_published=False,
                          logo_path='/static/test-logo.png')
    event.update(participants=[], matches=[], active_match_id=None, events=[])
    for number in range(1, 23):
        red, blue = f'test-red-{number}', f'test-blue-{number}'
        event['participants'].extend([
            dict(id=red, name=f'Test Rot {number}', club='Testverein Rot',
                 fields=dict(total_bouts=4, wins=3, losses=1, draws=0, birth_year=2002)),
            dict(id=blue, name=f'Test Blau {number}', club='Testverein Blau', fields=dict(total_bouts=0)),
        ])
        event['matches'].append(dict(
            id=f'test-bout-{number}', order=number, date='2026-12-19', time='19:00', play_area_id='ring',
            participant_1=red, participant_2=blue, fields=dict(time_status='event_start_placeholder'),
            participant_fields={red: dict(planned_weight=62.5), blue: dict(planned_weight=63.5)}))
    event['matches'].append(dict(event['matches'][-1], id='test-cancelled', order=23))
    path.write_text(json.dumps(event), encoding='utf-8')


async def exercise_old_profile_copy(admin, url, directory, click, get, workbook):
    """Veranstaltung mit älterer Boxen-Kopie ohne Zusatzfelder: Profil in einer Zeile übernehmen, dann die volle Mappe einlesen."""
    old = directory / 'alte-kopie.json'
    full_card(old)
    event = json.loads(old.read_text(encoding='utf-8'))
    event['event']['name'] = 'Alte Kopie'
    event['event']['sport_profile'].update(fields=[], result_methods=[], official_roles=[])
    event.update(participants=[], matches=[], play_areas=[])
    old.write_text(json.dumps(event), encoding='utf-8')
    await admin.goto(url + '/events')
    await admin.locator('#json-import summary').click()
    await admin.locator('#import-file').set_input_files(old)
    await click(admin, '[data-action=confirm-import]')
    await click(admin, '[data-action=select-event][data-id=alte-kopie]')
    await expect(admin.locator('#active-event-name')).to_have_text('Alte Kopie')
    await admin.goto(url + '/config')
    # Schritt 1 ohne Editor: Auswahl und Knopf in einer Zeile, Hinweis auf die neuere Fassung in der Bibliothek.
    quick = admin.locator('#profile-quick')
    await expect(quick.locator('.state--warn')).to_contain_text('The library has a newer version of this profile (25 instead of 0 additional fields)')
    await expect(admin.locator('#profile-choice')).to_have_value('standard-boxing')
    await expect(admin.locator('#profile-editor')).not_to_have_attribute('open', '')
    await click(admin, '[data-action=profile-quick]')
    await expect(admin.locator('#message')).to_contain_text('Sport profile applied: Boxing')
    profile = (await get('/api/v1/tournament'))['event']['sport_profile']
    assert (len(profile['fields']), len(profile['result_methods']), len(profile['official_roles'])) == (25, 8, 2), profile
    await expect(quick.locator('.state--warn')).to_have_count(0)
    # Volle Mappe in die leere Veranstaltung: Namen zugeklappt, Übernehmen ohne Scrollen sichtbar.
    await admin.set_viewport_size({'width': 1366, 'height': 768})
    await admin.locator('.section-nav a[href="#csv-import"]').click()
    await admin.locator('#xlsx-file').set_input_files(workbook)
    preview = admin.locator('#csv-preview')
    await expect(preview).to_contain_text('44 new · 0 changed · 0 unchanged')
    await expect(preview.locator('details.preview-list > summary')).to_have_text(['Show 44 new entries', 'Show 23 new entries'])
    await expect(preview.locator('details.preview-list li').first).to_be_hidden()
    await expect(admin.locator('[data-action=csv-confirm]')).to_be_in_viewport()
    await admin.screenshot(path=ARTIFACTS / 'browser-workbook-preview.png')
    await click(admin, '[data-action=csv-confirm]')
    await expect(admin.locator('#message')).to_contain_text('Import applied.')
    state = await get('/api/v1/tournament')
    assert (len(state['participants']), len(state['matches'])) == (44, 23), (len(state['participants']), len(state['matches']))
    await admin.set_viewport_size({'width': 900, 'height': 1000})
    await admin.goto(url + '/events')


async def exercise_full_card(admin, operator, commentator, url, directory, click, get):
    fixture = directory / 'full-card.json'
    full_card(fixture)
    await admin.goto(url + '/events')
    await admin.locator('#json-import summary').click()
    await admin.locator('#import-file').set_input_files(fixture)
    await expect(admin.locator('#import-preview')).to_contain_text('44 Participants')
    await click(admin, '[data-action=confirm-import]')
    await click(admin, '[data-action=select-event][data-id=full-card]')
    await expect(admin.locator('#active-event-name')).to_have_text('Synthetischer Kampfabend')
    # Wiegetag mit der Arbeitsmappe (#65): deutsche Mappe laden, Wiegegewichte eintragen, nach der Vorschau übernehmen.
    workbook = directory / 'wiegen.xlsx'
    workbook.write_bytes(await (await admin.request.get(url + '/api/v1/xlsx?language=de')).body())
    book = openpyxl.load_workbook(workbook)
    plan = book['Spielplan']
    header = {cell.value: cell.column for cell in plan[1]}
    row = next(r for r in range(2, plan.max_row + 1) if plan.cell(r, header['ID']).value == 'test-bout-22')
    for corner, weight in (('Rote Ecke', 62.9), ('Blaue Ecke', 63.4)):
        title = next(title for title in header if title and title.startswith('Wiegegewicht') and title.endswith(corner))
        plan.cell(row, header[title]).value = weight
    book.save(workbook)
    await admin.goto(url + '/config')
    await admin.locator('.section-nav a[href="#csv-import"]').click()
    await admin.locator('#xlsx-file').set_input_files(workbook)
    await expect(admin.locator('#csv-preview h4')).to_have_text(['Veranstaltung', 'Teilnehmer', 'Spielplan'])
    await expect(admin.locator('#csv-preview')).to_contain_text('0 new · 0 changed · 44 unchanged')
    await expect(admin.locator('#csv-preview')).to_contain_text('0 new · 1 changed · 22 unchanged')
    await click(admin, '[data-action=csv-confirm]')
    await expect(admin.locator('#message')).to_contain_text('Import applied. 0 new · 1 changed')
    weighed = next(m for m in (await get('/api/v1/tournament'))['matches'] if m['id'] == 'test-bout-22')
    assert weighed['participant_fields'] == {'test-red-22': dict(planned_weight=62.5, weigh_in=62.9),
                                             'test-blue-22': dict(planned_weight=63.5, weigh_in=63.4)}, weighed
    await exercise_old_profile_copy(admin, url, directory, click, get, workbook)
    await click(admin, '[data-action=select-event][data-id=full-card]')
    await expect(admin.locator('#active-event-name')).to_have_text('Synthetischer Kampfabend')
    await commentator.goto(url + '/briefing')
    await expect(commentator.locator('#briefing-title')).to_have_text('Synthetischer Kampfabend')
    await expect(commentator.locator('#briefing-matches')).to_contain_text('The schedule has not been published yet.')
    await expect(commentator.locator('#briefing-next')).to_have_count(0)
    await admin.goto(url + '/config?match=test-cancelled#match-editor')
    await click(admin, '[data-action=remove-match]')
    await click(admin, '#remove-match-confirm')
    await expect(admin.locator('#message')).to_have_text('Match removed.')
    # Nach dem Entfernen zeigt die Liste wieder nur die Einträge; ein neuer Kampf beginnt mit „Neuer Eintrag“.
    editor = admin.locator('#match-editor')
    await expect(editor).to_be_hidden()
    await admin.locator('[data-new=matches]').click()
    # Sofort nach der Neuanlage erneut auswählen. Das Ende des Speicherns darf die Auswahl nicht leeren.
    new_id = await editor.locator('[name=id]').input_value()
    await editor.locator('[name=order]').fill('23')
    await editor.locator('[name=date]').fill('2026-12-19')
    await editor.locator('[name=time]').fill('20:00')
    await editor.locator('[name=play_area_id]').select_option('ring')
    await editor.locator('[name=participant_1]').select_option('test-red-2')
    await editor.locator('[name=participant_2]').select_option('test-blue-2')
    await click(admin, '#match-editor button[type=submit]')
    await admin.locator(f'[data-edit=matches][data-id="{new_id}"]').click()
    await click(admin, '[data-action=remove-match]')
    await click(admin, '#remove-match-confirm')
    await expect(admin.locator('#message')).to_have_text('Match removed.')
    await admin.locator('.section-nav a[href="#section-event"]').click()
    await admin.locator('[name=schedule_published]').check()
    await click(admin, 'form[data-kind=event] button[type=submit]')
    await expect(commentator.locator('#briefing-next')).to_contain_text('Testverein Blau')
    await expect(commentator.locator('#briefing-next')).not_to_contain_text('19:00')
    await expect(commentator.locator('#briefing-next')).to_contain_text('Declared weight 62.5 kg')
    await expect(commentator.locator('#briefing-next')).to_contain_text('Draws 0')
    await expect(commentator.locator('#briefing-next')).not_to_contain_text('2002')
    await expect(commentator.locator('.briefing-schedule li')).to_have_count(22)
    await operator.goto(url + '/')
    await expect(operator.locator('#next-match')).to_contain_text('Test Rot 1')
    completed = []
    for number in [1, *range(3, 23), 2]:
        match_id = f'test-bout-{number}'
        await click(operator, f'#next-match [data-action=start-planned][data-id="{match_id}"]')
        await expect(operator.locator('#name-L')).to_have_text(f'Test Rot {number}')
        await expect(operator.locator('#current-match .match-number')).to_have_text(f'#{24 if number == 2 else number}')
        if number == 1:
            await expect(commentator.locator('#briefing-current')).to_contain_text('Test Rot 1')
            await operator.locator('#next-match a').click()
            form = operator.locator('#match-editor')
            await expect(form.locator('[name=order]')).to_have_value('2')
            await form.locator('[name=participant_2]').select_option('test-blue-3')
            await expect(form.locator('[name="participant_field:2:planned_weight"]')).to_have_value('')
            await form.locator('[name="participant_field:2:weigh_in"]').fill('64.1')
            await form.locator('[name=order]').fill('24')
            # Rundenpause an einem zweiten Gerät erhöht die Revision; der Eintrag selbst bleibt unverändert.
            await admin.goto(url + '/')
            await click(admin, '[data-action=intermission]')
            await click(admin, '[data-action=intermission]')
            await click(operator, '#match-editor button[type=submit]')
            await expect(operator.locator('#message')).to_have_text('Saved.')
            await expect(form.locator('[name=order]')).to_have_value('24')
            await expect(form.locator('[data-action=remove-match]')).to_be_enabled()
            await click(operator, 'a[href="/"]')
            await expect(operator.locator('#name-L')).to_have_text('Test Rot 1')
            await expect(operator.locator('#next-match')).to_contain_text('Test Rot 3')
        if number == 2:
            await expect(operator.locator('#name-R')).to_have_text('Test Blau 3')
            await expect(operator.locator('#live')).to_contain_text('Official weight 64.1 kg')
        if number != 9:  # Ein Abbruch im ersten Abschnitt, alle anderen mit zwei Rundenpausen.
            for period in (2, 3):
                await click(operator, '[data-action=intermission]')
                await click(operator, '[data-action=period-dialog]')
                await click(operator, '#period-confirm')
                await expect(operator.locator('#period-label')).to_contain_text(f'Round {period}')
        await click(operator, '[data-action=finish-dialog]')
        if number == 1:  # Die Entscheidung kommt erst nach dem Schlussgong.
            await click(operator, '#finish-confirm')
            await click(operator, '[data-action=result-dialog]')
        await operator.locator('#result-winner').select_option(f'test-red-{number}')
        await operator.locator('#result-method').select_option('rsc' if number == 9 else 'points')
        await click(operator, '#finish-confirm')
        await expect(operator.locator('#confirmed-result')).to_contain_text(f'Test Rot {number}')
        completed.append(match_id)
    assert len(set(completed)) == 22
    schedule = await get('/api/v1/schedule')
    assert schedule['event']['logo_path'] == '/static/test-logo.png'
    assert [match['id'] for match in schedule['matches']] == completed
    assert all(match['status'] == 'finished' and match['result'] for match in schedule['matches'])
    await expect(commentator.locator('#briefing-current')).to_contain_text('Win on points')
    await expect(commentator.locator('#briefing-next')).to_have_count(0)
    print('PASS: full 22-bout card; weigh-in via German workbook, quick start, 42 round changes, early stop, cancellations and mobile edits, results and commentator view.')


async def exercise_event_info(page, url, directory, get):
    values = dict(name='Beispielturnier', sport='Volleyball', organizer='SV Musterstadt', location='Musterhalle',
                  date_from='2026-12-19', date_to='2026-12-19', start_time='18:30', timezone='Europe/Berlin',
                  logo_path='logos/turnier.svg', organizer_logo_path='logos/verein.svg')

    async def verify(expected):
        live, schedule = await get('/api/v1/live'), await get('/api/v1/schedule')
        assert live['event'] == schedule['event'] == expected
        assert live['source'] == schedule['source']
        assert not schedule['published'] and not schedule['matches']

    for kind in ('manual', 'csv', 'json'):
        await page.goto(url + '/events')
        await expect(page.locator('#connection')).to_contain_text('Connected')
        if kind == 'json':
            fixture = directory / 'metadata.json'
            fixture.write_text(json.dumps(dict(schema_version=1, event=values)), encoding='utf-8')
            await page.locator('#json-import summary').click()
            await page.locator('#import-file').set_input_files(fixture)
            await page.locator('[data-action=confirm-import]').click()
        else:
            await page.locator('#new-event > summary').click()
            form = page.locator('#create-event')
            await form.locator('#new-profile').select_option(label='Volleyball')
            if kind == 'manual':
                await page.locator('#new-more > summary').click()
            if kind == 'csv':
                await page.locator('#new-csv').set_input_files(ROOT / 'examples/csv/veranstaltung.csv')
            for key, value in values.items():
                control = form.locator(f'[name="{key}"]')
                if kind == 'manual':
                    await control.fill(value)
                else:
                    await expect(control).to_have_value(value)
            await form.locator('button[type=submit]').click()
        item = page.locator('#catalog-list article').filter(has_text=values['name'])
        await expect(item).to_have_count(1)
        await item.locator('[data-action=select-event]').click()
        await expect(page.locator('#active-event-name')).to_have_text(values['name'])
        await verify(values)
        await page.goto(url + '/config'); await page.locator('.section-nav a[href="#section-event"]').click()
        form = page.locator('form[data-kind=event]')
        for key, value in values.items():
            await expect(form.locator(f'[name="{key}"]')).to_have_value(value)
        corrected = dict(values, name='Turnier ' + kind, location='Halle 2', start_time='00:00')
        for key in ('name', 'location', 'start_time'):
            await form.locator(f'[name="{key}"]').fill(corrected[key])
        await form.locator('button[type=submit]').click()
        await expect(page.locator('#message')).to_have_text('Saved.')
        await verify(corrected)
        await page.locator('#csv-lists > summary').click()
        await page.locator('#csv-event').set_input_files(dict(
            name='changes.csv', mimeType='text/csv', buffer=b'location;start_time\nHalle 3;\n'))
        await expect(page.locator('#csv-preview')).to_contain_text('Halle 2')
        await verify(corrected)
        await page.locator('[data-action=csv-confirm]').click()
        await expect(page.locator('#message')).to_contain_text('Import applied.')
        await expect(form.locator('[name=location]')).to_have_value('Halle 3')
        await verify(dict(corrected, location='Halle 3', start_time=None))
        assert await page.evaluate('document.documentElement.scrollWidth <= innerWidth')
    print('PASS: identical event metadata via manual creation, CSV and JSON, followed by manual and CSV edits.')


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
                    await expect(form.locator('[name=id]')).to_have_value('bout-01')
                    await expect(form.locator('[name="participant_field:2:weigh_in"]')).to_have_value('74.6')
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
                    await admin.locator('.section-nav a[href="#step-profile"]').click();await admin.locator('#profile-editor > summary').click()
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
                    commentator = await browser.new_page(viewport={'width': 800, 'height': 850})
                    commentator.on('pageerror', lambda error: errors.append(str(error)))
                    await exercise_full_card(admin, operator, commentator, url, directory, click, get)
                    await exercise_event_info(operator, url, directory, get)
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
