"""Oberflächen in allen Geräteklassen prüfen (#64).

Startet einen Testserver mit synthetischen Veranstaltungen (Boxen, Blindenfußball,
Showdown) und prüft jede Seite in den Abnahmeauflösungen:

- kein horizontales Scrollen der Seite,
- alle wesentlichen Bedienelemente der Live-Bedienung ohne Scrollen sichtbar,
- nur die gewählte Sprache sichtbar.

Mit ``--screenshots VERZEICHNIS`` entstehen Bildschirmfotos je Seite, Zustand und
Auflösung; mit ``--report`` werden Abweichungen nur gemeldet statt als Fehler gewertet.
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

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from livescore.profiles import standard_profiles  # noqa: E402

ARTIFACTS = ROOT / '.test-artifacts'
VIEWPORTS = [  # Name, Breite, Höhe, Touch
    ('smartphone', 390, 844, True), ('smartphone-quer', 844, 390, True),
    ('tablet', 768, 1024, True), ('tablet-quer', 1024, 768, True),
    ('notebook', 1366, 768, False), ('full-hd', 1920, 1080, False), ('4k', 3840, 2160, False),
]
LIVE_CONTROLS = {  # Zustand der Live-Bedienung → Bedienelemente, die ohne Scrollen sichtbar sein müssen
    'boxen-vor-start': ['#next-match [data-action=start-planned]'],
    'boxen-live': ['[data-action=intermission]', '[data-action=finish-dialog]'],
    'boxen-pause': ['[data-action=period-dialog]', '[data-action=finish-dialog]'],
    'boxen-ende': ['[data-action=result-dialog]'],
    'fussball-live': ['[data-action="score-L-1"]', '[data-action="score-R-1"]', '[data-action=undo]',
                      '[data-action=counter][data-side=L][data-delta="1"]', '[data-action=counter][data-side=R][data-delta="1"]',
                      '[data-action=intermission]', '[data-action=finish-dialog]'],
    'showdown-live': ['[data-action="score-L-1"]', '[data-action="score-R-1"]', '[data-action=undo]',
                      '[data-action="sets-L-1"]', '[data-action="sets-R-1"]', '[data-action=finish-dialog]'],
}
# Wörter, die nur in einer anderen Sprache vorkommen; ihr Auftauchen zeigt gemischte Sprachen.
LONGEST_MESSAGE = 'Verbindung unterbrochen. Aktion möglicherweise gespeichert; aktuellen Stand prüfen, bevor erneut gebucht wird.'
FOREIGN = {'de': ['Red corner', 'Blue corner', 'Červený roh', 'Rest period', 'Minutová pauza mezi koly']}


def boxing_card(path):
    event = json.loads((ROOT / 'examples/boxen-beispiel-2026.json').read_text(encoding='utf-8'))
    event['event'].update(name='Synthetischer Kampfabend', location='Probehalle', schedule_published=True)
    event.update(participants=[], matches=[], active_match_id=None, events=[])
    for number in range(1, 23):
        red, blue = f'test-red-{number}', f'test-blue-{number}'
        event['participants'].extend([
            dict(id=red, name=f'Test Rot {number}', club='Testverein Rot',
                 fields=dict(total_bouts=12, wins=8, losses=3, draws=1, stance='orthodox')),
            dict(id=blue, name=f'Test Blau {number}', club='Boxclub Blau', fields=dict(total_bouts=3)),
        ])
        event['matches'].append(dict(
            id=f'test-bout-{number}', order=number, date='2026-12-19', time='19:00', play_area_id='ring',
            participant_1=red, participant_2=blue, fields=dict(weight_category='Elite 63,5 kg', rounds=3),
            participant_fields={red: dict(planned_weight=62.5, weigh_in=62.9), blue: dict(planned_weight=63.5)}))
    path.write_text(json.dumps(event), encoding='utf-8')


def showdown_event(path):
    profile = next(entry.profile for entry in standard_profiles() if entry.id == 'standard-showdown')
    players = ['Anna Probe', 'Berta Muster', 'Carla Beispiel', 'Dora Test']
    event = dict(schema_version=1, revision=0, events=[], active_match_id=None,
                 event=dict(name='Showdown-Testturnier', date_from='2026-12-19', date_to='2026-12-19',
                            location='Testhalle', schedule_published=True,
                            sport_profile=profile.model_dump(mode='json')),
                 play_areas=[dict(id='table-1', label='Table 1')], referees=[],
                 participants=[dict(id=f'player-{i}', name=name, club='SV Probe') for i, name in enumerate(players)],
                 matches=[dict(id=f'game-{i}', order=i + 1, date='2026-12-19', time=f'1{i}:00', play_area_id='table-1',
                               participant_1=f'player-{2 * i}', participant_2=f'player-{2 * i + 1}') for i in range(2)])
    path.write_text(json.dumps(event), encoding='utf-8')


async def run(executable, screenshots, report):
    ARTIFACTS.mkdir(exist_ok=True)
    findings = []
    with tempfile.TemporaryDirectory(dir=ARTIFACTS) as temporary:
        directory = Path(temporary)
        with socket.socket() as sock:
            sock.bind(('127.0.0.1', 0)); port = sock.getsockname()[1]
        url = f'http://127.0.0.1:{port}'
        config = directory / 'server.yml'
        config.write_text(f'bind_host: 127.0.0.1\nport: {port}\ndata_dir: data\nauth:\n  enabled: false\n')
        environment = dict(os.environ, TMPDIR=str(directory), XDG_CACHE_HOME=str(directory / 'cache'),
                           XDG_CONFIG_HOME=str(directory / 'config'))
        boxing_card(directory / 'boxen.json'); showdown_event(directory / 'showdown.json')
        with (ARTIFACTS / 'browser-layout-server.log').open('w') as log:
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
                    errors = []

                    async def page_for(width, height, touch):
                        context = await browser.new_context(viewport={'width': width, 'height': height},
                                                            is_mobile=touch and width < 1000, has_touch=touch)
                        await context.add_init_script("try { localStorage.setItem('livescore-language','de') } catch (e) {}")
                        page = await context.new_page()
                        page.on('pageerror', lambda error: errors.append(str(error)))
                        return page

                    control = await page_for(1366, 768, False)

                    async def click(selector):
                        item = control.locator(selector); await expect(item).to_be_enabled(); await item.click()

                    async def catalog():
                        return await (await control.request.get(url + '/api/v1/event-catalog')).json()

                    async def import_and_select(file, name):
                        await control.goto(url + '/events')
                        await control.locator('#json-import summary').click()
                        await control.locator('#import-file').set_input_files(file)
                        await click('[data-action=confirm-import]')
                        await expect(control.locator('#message')).not_to_be_empty()
                        events = (await catalog())['items']
                        event_id = next(item['id'] for item in events if (item.get('event') or {}).get('name') == name)
                        await click(f'[data-action=select-event][data-id="{event_id}"]')
                        await control.goto(url + '/')

                    async def check(state, path, controls=()):
                        for label, width, height, touch in VIEWPORTS:
                            page = await page_for(width, height, touch)
                            await page.goto(url + path)
                            await page.wait_for_load_state('networkidle')
                            await page.wait_for_timeout(150)
                            # Gemessen wird gegen die eingestellte Größe: Die mobile Emulation zoomt bei
                            # Überbreite heraus und vergrößert dabei innerWidth und innerHeight.
                            metrics = await page.evaluate('''([selectors, width, height]) => ({
                                overflow: document.documentElement.scrollWidth - width,
                                height: document.documentElement.scrollHeight, viewport: height,
                                text: document.body.innerText,
                                hidden: selectors.filter(s => { const el = document.querySelector(s);
                                    if (!el) return true; const r = el.getBoundingClientRect();
                                    return r.width === 0 || r.bottom > height || r.right > width || r.top < 0; })})''',
                                [list(controls), width, height])
                            name = f'{state}-{label}'
                            if path == '/':
                                # Die längste Meldung der Bedienung muss in die Zeile fester Höhe passen.
                                clipped = await page.evaluate('''text => { const box = document.querySelector('#message');
                                    box.textContent = text; const clipped = box.scrollHeight > box.clientHeight + 1;
                                    box.textContent = ''; return clipped; }''', LONGEST_MESSAGE)
                                if clipped:
                                    findings.append(f'{name}: längste Meldung abgeschnitten')
                            if metrics['overflow'] > 0:
                                findings.append(f'{name}: horizontal {metrics["overflow"]} px zu breit')
                            for selector in metrics['hidden']:
                                findings.append(f'{name}: {selector} nicht ohne Scrollen sichtbar')
                            for word in FOREIGN['de']:
                                if word in metrics['text']:
                                    findings.append(f'{name}: fremdsprachiger Text „{word}“')
                            if screenshots:
                                await page.screenshot(path=str(Path(screenshots) / f'{name}.png'))
                                if metrics['height'] > metrics['viewport']:
                                    await page.screenshot(path=str(Path(screenshots) / f'{name}-ganz.png'), full_page=True)
                            print(f'{name}: Höhe {metrics["height"]}/{metrics["viewport"]} px', flush=True)
                            await page.context.close()

                    async def check_confirmation(state, action, confirm):
                        # Zweiter Schritt (#73): deckungsgleich über der Spielkachel, vollständig im Bild, die Kachel
                        # behält ihre Größe; Zurück und Bestätigen ohne Scrollen erreichbar.
                        for label, width, height, touch in VIEWPORTS:
                            page = await page_for(width, height, touch)
                            await page.goto(url + '/'); await page.wait_for_load_state('networkidle')
                            before = await page.locator('#current-match').bounding_box()
                            await page.locator(f'[data-action={action}]').click()
                            await expect(page.locator('#current-match > dialog[open]')).to_be_visible()
                            box = await page.evaluate('''confirm => { const rect = element => { const r = element.getBoundingClientRect();
                                    return [r.left, r.top, r.right, r.bottom]; };
                                const tile = document.querySelector('#current-match'), dialog = tile.querySelector('dialog[open]');
                                return {tile: rect(tile), dialog: rect(dialog), confirm: rect(document.querySelector(confirm)),
                                        back: rect(dialog.querySelector('.confirm-buttons button'))}; }''', confirm)
                            name = f'{state}-{action}-{label}'
                            tile, dialog = box['tile'], box['dialog']
                            if (abs(tile[2] - tile[0] - before['width']) > .5 or abs(tile[3] - tile[1] - before['height']) > .5):
                                findings.append(f'{name}: Spielkachel ändert ihre Größe')
                            if dialog[0] < tile[0] - .5 or dialog[1] < tile[1] - .5 or dialog[2] > tile[2] + .5 or dialog[3] > tile[3] + .5:
                                findings.append(f'{name}: Bestätigung ragt über die Spielkachel')
                            for part in ('dialog', 'confirm', 'back'):
                                if box[part][1] < -.5 or box[part][3] > height + .5 or box[part][2] > width + .5:
                                    findings.append(f'{name}: {part} nicht vollständig im Bild')
                            if screenshots:
                                await page.screenshot(path=str(Path(screenshots) / f'{name}.png'))
                            await page.context.close()

                    # Boxen: Kampfabend mit 22 Kämpfen in vier Zuständen.
                    await import_and_select(directory / 'boxen.json', 'Synthetischer Kampfabend')
                    await check('boxen-vor-start', '/', LIVE_CONTROLS['boxen-vor-start'])
                    await check('kommentatoren-vor-start', '/briefing')
                    await check('veranstaltungen', '/events')
                    await check('konfiguration', '/config')
                    await click('#next-match [data-action=start-planned]')
                    await check('boxen-live', '/', LIVE_CONTROLS['boxen-live'])
                    await check_confirmation('boxen-live', 'finish-dialog', '#finish-confirm')
                    await check_confirmation('boxen-live', 'reset-dialog', '#reset-confirm')
                    await check('kommentatoren-live', '/briefing')
                    # Zustand als Wort (UI-Standard): LÄUFT statt LIVE, Pause wartet, fehlende Entscheidung Warnung.
                    status = control.locator('#current-match .status')
                    await expect(status).to_have_text('LÄUFT'); await expect(status).to_have_class(re.compile(r'\blive\b'))
                    await click('[data-action=intermission]')
                    await expect(status).to_have_class(re.compile(r'\bintermission\b'))
                    await check('boxen-pause', '/', LIVE_CONTROLS['boxen-pause'])
                    await check_confirmation('boxen-pause', 'period-dialog', '#period-confirm')
                    await click('[data-action=finish-dialog]'); await click('#finish-confirm')
                    await expect(status).to_have_class(re.compile(r'\bpending\b'))
                    await expect(status).to_have_text('BEENDET · Entscheidung fehlt')
                    await check('boxen-ende', '/', LIVE_CONTROLS['boxen-ende'])
                    await check_confirmation('boxen-ende', 'result-dialog', '#finish-confirm')
                    await check_confirmation('boxen-ende', 'reopen-dialog', '#reopen-confirm')

                    # Kopfband: Verbindung mit Uhrzeit, eigene Seite ohne Link, Seiten in fester Reihenfolge.
                    await expect(control.locator('#connection')).to_have_text(re.compile(r'^Verbunden · \d\d:\d\d:\d\d$'))
                    await expect(control.locator('#nav-live')).to_have_attribute('aria-current', 'page')
                    assert await control.locator('.app-nav > *').all_inner_texts() == ['Bedienung', 'Kommentatoren', 'Veranstaltungen', 'Einrichtung']
                    # Hell/Dunkel: ohne Auswahl Bedienung dunkel, Kommentatoren hell; eine Auswahl gilt für alle Seiten, ohne Neuladen.
                    mode = lambda page: page.evaluate("document.documentElement.getAttribute('data-mode')")
                    assert await mode(control) is None
                    await control.goto(url + '/briefing'); assert await mode(control) == 'light'
                    await control.goto(url + '/')
                    await expect(control.locator('#mode-toggle')).to_have_text('Hell')
                    await control.locator('#mode-toggle').click()
                    assert await mode(control) == 'light'; await expect(control.locator('#mode-toggle')).to_have_text('Dunkel')
                    await control.reload(); assert await mode(control) == 'light'
                    await control.goto(url + '/config'); assert await mode(control) == 'light'
                    await control.locator('#mode-toggle').click(); assert await mode(control) == 'dark'
                    await control.goto(url + '/briefing'); assert await mode(control) == 'dark'
                    await control.evaluate("localStorage.removeItem('rp-mode')"); await control.goto(url + '/')

                    # Blindenfußball mit Score, Teamfouls und Undo.
                    await import_and_select(ROOT / 'examples/prague-2026.json', '13th Cup of Central Europe Cities 2026')
                    await click('[data-action=select][data-id="match-001"]')
                    await click('[data-action=prepare]'); await click('[data-action=start]')
                    await click('[data-action="score-L-1"]')
                    await check('fussball-live', '/', LIVE_CONTROLS['fussball-live'])
                    await click('[data-action=finish-dialog]'); await click('#finish-confirm')  # gibt den Veranstaltungswechsel frei

                    # Showdown mit Sätzen und Satzpunkten.
                    await import_and_select(directory / 'showdown.json', 'Showdown-Testturnier')
                    await click('#next-match [data-action=start-planned]')
                    await check('showdown-live', '/', LIVE_CONTROLS['showdown-live'])
                    await browser.close()
                assert not errors, errors
            finally:
                process.terminate(); process.wait(timeout=10)
    for finding in findings:
        print('BEFUND:', finding)
    if findings and not report:
        raise SystemExit(f'{len(findings)} Befunde')
    print(f'PASS: {len(VIEWPORTS)} Auflösungen, Live-Bedienung ohne Scrollen, kein horizontales Scrollen, nur DE sichtbar.'
          if not findings else f'BERICHT: {len(findings)} Befunde')


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--chromium')
    parser.add_argument('--screenshots')
    parser.add_argument('--report', action='store_true')
    arguments = parser.parse_args()
    if arguments.screenshots:
        Path(arguments.screenshots).mkdir(parents=True, exist_ok=True)
    asyncio.run(run(arguments.chromium, arguments.screenshots, arguments.report))
