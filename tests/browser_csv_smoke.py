"""CSV-Listen (#33) und Arbeitsmappe (#65) im Browser: neue Veranstaltung allein aus der Mappe einrichten (Admin),
Vorschau, Fehler, Wiederimport und laufender Kampf (Operator)."""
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
from uuid import uuid4

import openpyxl
from playwright.async_api import async_playwright, expect
import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from livescore.auth import hash_password  # noqa: E402
from livescore.models import State  # noqa: E402
from livescore import xlsx_import  # noqa: E402
ARTIFACTS = ROOT / '.test-artifacts'
EXAMPLES = ROOT / 'examples/csv'


async def run(executable):
    ARTIFACTS.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(dir=ARTIFACTS) as temporary:
        directory = Path(temporary)
        with socket.socket() as sock:
            sock.bind(('127.0.0.1', 0)); port = sock.getsockname()[1]
        url = f'http://127.0.0.1:{port}'
        (directory / 'server.yml').write_text(
            f'bind_host: 127.0.0.1\nport: {port}\ndata_dir: data\nauth:\n  enabled: true\n  file: auth.yml\n')
        (directory / 'auth.yml').write_text(yaml.safe_dump(dict(users={
            name: dict(role=name, password_hash=hash_password(name), default_password=False) for name in ('admin', 'operator')})))
        # Synthetische Boxveranstaltung mit Profil, Ring und Officials, aber ohne Teilnehmer und Kämpfe.
        event = json.loads((ROOT / 'examples/boxen-beispiel-2026.json').read_text(encoding='utf-8'))
        event.update(participants=[], matches=[], events=[], active_match_id=None)
        (directory / 'data/events').mkdir(parents=True)
        (directory / 'data/events/box.json').write_text(json.dumps(event, ensure_ascii=False), encoding='utf-8')
        (directory / 'data/active-event.json').write_text(json.dumps(dict(active_event_id='box', selection_token=str(uuid4()))))
        files = directory / 'files'; files.mkdir()
        (files / 'fehler.csv').write_text('id;date;time;play_area;participant_1;participant_2\n'
                                          'b1;19.12.2026;18:15;Ring;alex-muster;ben-beispiel\n'
                                          'b2;19.12.2026;18:45;Ring;dana-test;niemand\n', encoding='utf-8')
        # Arbeitsmappe einer vollständig eingerichteten Veranstaltung, wie sie „Arbeitsmappe mit aktuellem Stand“ liefert.
        example = State.model_validate_json((ROOT / 'examples/boxen-beispiel-2026.json').read_text(encoding='utf-8'))
        (files / 'vollstaendig.xlsx').write_bytes(xlsx_import.workbook(example, 'en'))
        (files / 'latin1.csv').write_bytes('id;name\nx;Müller\n'.encode('latin-1'))
        (files / 'teilnehmer.csv').write_text((EXAMPLES / 'boxen-teilnehmer.csv').read_text(encoding='utf-8')
                                              .replace('TJ Vzor', 'TJ Nový'), encoding='utf-8')
        (files / 'kampfplan.csv').write_text((EXAMPLES / 'boxen-kampfplan.csv').read_text(encoding='utf-8')
                                             .replace('19:15', '19:30'), encoding='utf-8')
        environment = dict(os.environ, TMPDIR=str(directory), XDG_CACHE_HOME=str(directory / 'cache'),
                           XDG_CONFIG_HOME=str(directory / 'config'))
        with (ARTIFACTS / 'browser-csv-server.log').open('w') as log:
            process = subprocess.Popen([sys.executable, '-m', 'livescore', '--config', str(directory / 'server.yml')],
                                       cwd=ROOT, env=environment, stdout=log, stderr=log)
            try:
                for _ in range(100):
                    try:
                        with urlopen(url + '/api/version', timeout=.2): break
                    except OSError: time.sleep(.05)
                else: raise RuntimeError('Server timeout')
                async with async_playwright() as p:
                    browser = await p.chromium.launch(headless=True, env=environment,
                                                      **({'executable_path': executable} if executable else {}))
                    phone = await (await browser.new_context(viewport={'width': 390, 'height': 900}, accept_downloads=True)).new_page()
                    desk = await (await browser.new_context(viewport={'width': 900, 'height': 900})).new_page()
                    errors = []
                    for page in (phone, desk): page.on('pageerror', lambda error: errors.append(str(error)))

                    async def login(page):
                        await page.goto(url + '/login')
                        await page.locator('#username').fill('operator'); await page.locator('#password').fill('operator')
                        await page.locator('#login-form button').click()
                        await expect(page).to_have_url(url + '/')

                    async def click(page, selector):
                        item = page.locator(selector); await expect(item).to_be_enabled(); await item.click()

                    async def get(path):
                        return await (await phone.request.get(url + path)).json()

                    async def upload(kind, name, summary):
                        await phone.locator(f'#csv-{kind}').set_input_files(files / name)
                        await expect(phone.locator('#csv-preview')).to_contain_text(summary)

                    # Admin: neue Veranstaltung mit Sportprofil anlegen und allein aus der Arbeitsmappe einrichten.
                    admin = await (await browser.new_context(viewport={'width': 900, 'height': 900}, accept_downloads=True)).new_page()
                    admin.on('pageerror', lambda error: errors.append(str(error)))
                    await admin.goto(url + '/login')
                    await admin.locator('#username').fill('admin'); await admin.locator('#password').fill('admin')
                    await admin.locator('#login-form button').click()
                    await expect(admin).to_have_url(url + '/')
                    await admin.goto(url + '/events')
                    await admin.locator('#new-event > summary').click()
                    # Ablauf: zuerst das Sportprofil, dann Name und Datum; alles Weitere ist optional und zugeklappt.
                    assert await admin.locator('#create-event').evaluate(
                        "form => [...form.elements].filter(e => e.name).slice(0, 4).map(e => e.name)") == [
                        'sport_profile', 'name', 'date_from', 'date_to']
                    await expect(admin.locator('#new-more')).not_to_have_attribute('open', '')
                    await expect(admin.locator('#new-location')).to_be_hidden()
                    await expect(admin.locator('#new-profile option')).to_contain_text(['Boxing'])
                    await admin.locator('#new-name').fill('Neue Mappe')
                    await admin.locator('#new-from').fill('2026-12-19'); await admin.locator('#new-to').fill('2026-12-19')
                    await admin.locator('#create-event button[type=submit]').click()
                    assert not await admin.locator('#catalog-list [data-id=neue-mappe-2026]').count(), 'ohne Sportprofil angelegt'
                    await admin.locator('#new-profile').select_option(label='Boxing')
                    await admin.locator('#create-event button[type=submit]').click()
                    await click(admin, '[data-action=select-event][data-id=neue-mappe-2026]')
                    # Nach dem Auswählen führt „Einrichten“ in die Einrichtung; leere Schritte nennen die Handlung.
                    await admin.locator('[data-event-id=neue-mappe-2026] a[href="/config"]').click()
                    await expect(admin).to_have_url(url + '/config')
                    await expect(admin.locator('#active-event-name')).to_have_text('Neue Mappe')
                    await expect(admin.locator('#state-profile')).to_contain_text('Boxing')
                    await expect(admin.locator('#state-import .state--warn')).to_be_visible()
                    await expect(admin.locator('#state-participants .state--warn')).to_contain_text('No participants yet')
                    await expect(admin.locator('form[data-kind=participants]')).to_be_hidden()
                    await admin.locator('.section-nav a[href="#csv-import"]').click()
                    await admin.locator('#xlsx-file').set_input_files(files / 'vollstaendig.xlsx')
                    preview = admin.locator('#csv-preview')
                    await expect(preview.locator('h4')).to_have_text(['Event', 'Participants', 'Schedule'])
                    for text in ('0 new · 1 changed · 0 unchanged', '4 new · 0 changed · 0 unchanged', '3 new · 0 changed · 0 unchanged',
                                 'New play areas: „Ring“', 'New officials: „Chris Probe“, „Fritzi Vorlage“'):
                        await expect(preview).to_contain_text(text)
                    await admin.locator('#csv-import').screenshot(path=ARTIFACTS / 'browser-xlsx-new-event.png')
                    await click(admin, '[data-action=csv-confirm]')
                    await expect(admin.locator('#message')).to_contain_text('Import applied. 7 new · 1 changed')
                    # Was die Arbeitsmappe gefüllt hat, erscheint als erledigt.
                    await expect(admin.locator('#state-participants .state--normal')).to_have_text('4 participants')
                    await expect(admin.locator('#state-matches .state--normal')).to_have_text('3 matches')
                    await expect(admin.locator('#state-play-areas .state--normal')).to_have_text('1 play area · Ring')
                    await expect(admin.locator('#saved-import')).to_contain_text('vollstaendig.xlsx')
                    created = await (await admin.request.get(url + '/api/v1/tournament')).json()
                    assert (created['active_event_id'], created['event']['name'], created['event']['sport_profile']['sport']) == (
                        'neue-mappe-2026', 'Box-Beispielveranstaltung 2026', 'boxing'), created['event']
                    assert [a['label'] for a in created['play_areas']] == ['Ring'], created['play_areas']
                    assert (len(created['participants']), len(created['matches'])) == (4, 3), created
                    # Korrektur in der Mappe mit aktuellem Stand: erneut einlesen ändert genau diesen Wert.
                    async with admin.expect_download() as info:
                        await admin.locator('#xlsx-current').click()
                    await (await info.value).save_as(files / 'neu-export.xlsx')
                    book = openpyxl.load_workbook(files / 'neu-export.xlsx')
                    title = lambda sheet, text: next(c.column for c in sheet[1] if c.value == text)
                    plan = book['Schedule']
                    plan.cell(2, title(plan, 'Official weight (kg) · Red corner')).value = 63.1
                    book.save(files / 'neu-korrektur.xlsx')
                    await admin.locator('#xlsx-file').set_input_files(files / 'neu-korrektur.xlsx')
                    await expect(preview).to_contain_text('0 new · 1 changed · 2 unchanged')
                    await click(admin, '[data-action=csv-confirm]')
                    await expect(admin.locator('#message')).to_contain_text('Import applied. 0 new · 1 changed')
                    first = next(m for m in (await (await admin.request.get(url + '/api/v1/tournament')).json())['matches'] if m['id'] == 'bout-01')
                    assert first['participant_fields'][first['participant_1']]['weigh_in'] == 63.1, first
                    # Die Bedienung zeigt die eingerichtete Veranstaltung; danach zurück zur Testveranstaltung der Operatoren.
                    await admin.goto(url + '/')
                    await expect(admin.locator('[data-action=select][data-id=bout-01]')).to_be_visible()
                    await admin.goto(url + '/events')
                    await click(admin, '[data-action=select-event][data-id=box]')
                    await expect(admin.locator('[data-action=select-event][data-id=box]')).to_be_disabled()

                    # Operator ohne Admin-Anmeldung: Zugang über die Kopfzeile der Bedienung.
                    await login(phone); await login(desk)
                    await click(phone, '#config-link')
                    await expect(phone).to_have_url(url + '/config')
                    await expect(phone.locator('#active-event-name')).to_have_text('Box-Beispielveranstaltung 2026')
                    await phone.locator('#csv-lists > summary').click()
                    async with phone.expect_download() as info:
                        await phone.locator('a[href="/api/v1/csv/participants"]').click()
                    template = Path(await (await info.value).path()).read_bytes()
                    assert template.startswith('﻿id;name;short_name;'.encode()), template[:40]

                    # Datei in anderer Kodierung: verständlicher Hinweis, nichts gesendet.
                    await phone.locator('#csv-participants').set_input_files(files / 'latin1.csv')
                    await expect(phone.locator('#message')).to_have_text('The file is not UTF-8. In Excel, save it as “CSV UTF-8”.')
                    await upload('participants', 'teilnehmer.csv', '6 new · 0 changed · 0 unchanged')
                    await click(phone, '[data-action=csv-confirm]')
                    await expect(phone.locator('#message')).to_contain_text('Import applied.')
                    await expect(phone.locator('#list-participants button')).to_have_count(6)

                    # Fehler mit Zeile und Spalte; ohne Übernahmeknopf.
                    await upload('matches', 'fehler.csv', 'The file contains errors. Nothing was imported.')
                    await expect(phone.locator('#csv-preview li')).to_have_text(
                        ['Line 3 · participant_2 „niemand“: Participant not found; import the participant list first.'])
                    await expect(phone.locator('[data-action=csv-confirm]')).to_have_count(0)
                    await click(phone, '[data-csv-discard]')
                    await expect(phone.locator('#csv-preview')).to_be_hidden()
                    assert (await get('/api/v1/tournament'))['matches'] == []

                    (files / 'original.csv').write_text((EXAMPLES / 'boxen-kampfplan.csv').read_text(encoding='utf-8'), encoding='utf-8')
                    await upload('matches', 'original.csv', '3 new · 0 changed · 0 unchanged')
                    await click(phone, '[data-action=csv-confirm]')
                    await expect(phone.locator('#message')).to_contain_text('Import applied.')
                    schedule = await get('/api/v1/schedule')
                    assert [m['id'] for m in schedule['matches']] == ['bout-01', 'bout-02', 'bout-03'], schedule

                    # Zweiter Operator startet Kampf 1; die Kopfzeile behält den Zugang.
                    await desk.reload()
                    await click(desk, '[data-action=select][data-id=bout-01]')
                    await click(desk, '[data-action=prepare]'); await click(desk, '[data-action=start]')
                    await expect(desk.locator('#config-link')).to_have_text('Setup')
                    await expect(phone.locator('#config-status')).to_contain_text('A match is prepared or live')
                    await expect(phone.locator('form[data-kind=event] [name=name]')).to_be_disabled()
                    await expect(phone.locator('[data-edit=participants][data-id=alex-muster]')).to_be_disabled()

                    # Während des Kampfes: andere Teilnehmer korrigieren und Kampfplan erneut einlesen.
                    await click(phone, '[data-edit=participants][data-id=dana-test]')
                    form = phone.locator('form[data-kind=participants]')
                    await form.locator('[name=club]').fill('BC Neu')
                    await click(phone, 'form[data-kind=participants] button[type=submit]')
                    await expect(phone.locator('#message')).to_have_text('Saved.')
                    await upload('participants', 'teilnehmer.csv', '0 new · 1 changed · 5 unchanged')
                    await expect(phone.locator('#csv-preview')).to_contain_text('club: „BC Neu“ → „“')
                    await expect(phone.locator('#csv-preview')).to_contain_text('Changed entries are overwritten')
                    await phone.locator('#csv-import').screenshot(path=ARTIFACTS / 'browser-csv-preview.png')
                    await click(phone, '[data-csv-discard]')
                    await upload('matches', 'kampfplan.csv', '0 new · 1 changed · 2 unchanged')
                    await expect(phone.locator('#csv-preview')).to_contain_text('time: „19:15“ → „19:30“')
                    await click(phone, '[data-action=csv-confirm]')
                    await expect(phone.locator('#message')).to_contain_text('Import applied.')
                    live = await get('/api/v1/live')
                    assert live['status'] == 'live' and live['match_id'] == 'bout-01', live
                    bout = next(m for m in (await get('/api/v1/schedule'))['matches'] if m['id'] == 'bout-03')
                    assert bout['time'] == '19:30:00', bout

                    # Arbeitsmappe (#65) mit aktuellem Stand laden, ändern und während des Kampfes wieder einlesen.
                    async with phone.expect_download() as info:
                        await phone.locator('#xlsx-current').click()
                    download = await info.value
                    assert download.suggested_filename.endswith('.xlsx'), download.suggested_filename
                    await download.save_as(files / 'export.xlsx')
                    book = openpyxl.load_workbook(files / 'export.xlsx')
                    column = lambda sheet, title: next(c.column for c in sheet[1] if c.value == title)
                    people = book['Participants']
                    row = next(r for r in range(2, people.max_row + 1) if people.cell(r, column(people, 'ID')).value == 'dana-test')
                    people.cell(row, column(people, 'Club')).value = 'BC Mappe'
                    book.create_sheet('Notizen')['A1'] = 'eigene Notiz'
                    book.save(files / 'mappe.xlsx')
                    await phone.locator('#xlsx-file').set_input_files(files / 'mappe.xlsx')
                    await expect(phone.locator('#csv-preview h4')).to_have_text(['Event', 'Participants', 'Schedule'])
                    await expect(phone.locator('#csv-preview')).to_contain_text('0 new · 1 changed · 5 unchanged')
                    await expect(phone.locator('#csv-preview')).to_contain_text('club: „BC Neu“ → „BC Mappe“')
                    await expect(phone.locator('#csv-preview')).to_contain_text('Sheets not read: Notizen')
                    await phone.locator('#csv-import').screenshot(path=ARTIFACTS / 'browser-xlsx-preview.png')
                    await click(phone, '[data-action=csv-confirm]')
                    await expect(phone.locator('#message')).to_contain_text('Import applied. 0 new · 1 changed')
                    dana = next(p for p in (await get('/api/v1/tournament'))['participants'] if p['id'] == 'dana-test')
                    assert dana['club'] == 'BC Mappe', dana
                    assert (await get('/api/v1/live'))['status'] == 'live'

                    # Eine Formel im Datenblatt: Fehler mit Blatt und Zelle, ohne Übernahmeknopf.
                    plan = book['Schedule']
                    cell = plan.cell(2, column(plan, 'Time')); cell.value = '=1+1'
                    book.save(files / 'formel.xlsx')
                    await phone.locator('#xlsx-file').set_input_files(files / 'formel.xlsx')
                    await expect(phone.locator('#csv-preview li')).to_contain_text([f'Schedule · {cell.coordinate}'])
                    await expect(phone.locator('#csv-preview li')).to_contain_text(['Invalid value.'])
                    await expect(phone.locator('[data-action=csv-confirm]')).to_have_count(0)
                    await click(phone, '[data-csv-discard]')

                    # Spalten eines anderen Sportprofils: eine Zeile je Blatt mit ihren Namen und die Abhilfe mit Link auf Schritt 1.
                    book = openpyxl.load_workbook(files / 'mappe.xlsx')
                    people = book['Participants']
                    for title in ('Shoe size', 'Hair colour'): people.cell(1, people.max_column + 1).value = title
                    book.save(files / 'fremd.xlsx')
                    await phone.locator('#xlsx-file').set_input_files(files / 'fremd.xlsx')
                    await expect(phone.locator('#csv-preview li')).to_have_text(
                        ["Participants: Column is unknown or not part of the event's sport profile. „Shoe size“, „Hair colour“"])
                    await expect(phone.locator('#csv-preview')).to_contain_text('Remedy: the file matches a different or newer sport profile.')
                    # Der Operator kommt zu Schritt 1; dort ist die Profilpflege mit „nur Admin“ gesperrt.
                    await expect(phone.locator('#csv-preview a[href="#step-profile"]')).to_have_text('Go to step 1')
                    await expect(phone.locator('[data-action=csv-confirm]')).to_have_count(0)
                    await click(phone, '[data-csv-discard]')
                    assert not errors, errors
                    await browser.close()
                    print('PASS: admin created an event with the boxing profile and set it up from one workbook (event details, '
                          'participants, schedule, new play area and officials), corrected and re-imported it, saw unknown columns grouped with the remedy; '
                          'operator without admin login opened configuration from the live header, downloaded the '
                          'template, imported participants and schedule after preview, saw line errors and a non-UTF-8 hint, '
                          'and changed other entries and re-imported the schedule while bout 1 was live on a 390 px screen; '
                          'downloaded, edited and re-imported the workbook during the bout and saw a formula error with sheet and cell.')
            finally:
                if process.poll() is None: process.terminate(); process.wait(timeout=10)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(); parser.add_argument('--chromium')
    asyncio.run(run(parser.parse_args().chromium))
