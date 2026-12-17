"""Gemeinsamer UI-Standard der Oberflächen: Token-Datei, Hell/Dunkel, Farben nur über Variablen."""
import hashlib
from pathlib import Path
import re
import unittest

ROOT = Path(__file__).resolve().parents[1]
STATIC = ROOT / 'static'
# Übernommene Fassung der gemeinsamen Token-Datei. Eine neue Fassung ersetzt Datei und Wert im selben Pull Request.
TOKENS_VERSION = '1.1'
TOKENS_SHA256 = '3e998edb97ebc0d7e38ebbe663a64c602c4d8eb1eacf2e4c432eb50c68d4159c'
SETUP_PAGES = ('events.html', 'config.html', 'users.html', 'briefing.html', 'login.html')
OPERATOR_PAGE = 'index.html'
# Kopfband: dieselben Seiten in derselben Reihenfolge; die eigene Seite ist kein Link.
NAVIGATION = [('/', 'Bedienung'), ('/briefing', 'Kommentatoren'), ('/events', 'Veranstaltungen'), ('/config', 'Einrichtung')]
NAV_PAGES = {'index.html': '/', 'briefing.html': '/briefing', 'events.html': '/events', 'config.html': '/config', 'users.html': None}
COLOR = re.compile(r'#[0-9a-fA-F]{3,8}\b|rgba?\(|hsla?\(')


class TokenFileTest(unittest.TestCase):
    def test_copy_is_unchanged(self):
        data = (STATIC / 'ui-tokens.css').read_bytes()
        self.assertEqual(hashlib.sha256(data).hexdigest(), TOKENS_SHA256)
        self.assertIn(f'Version {TOKENS_VERSION}', data.decode('utf-8').splitlines()[0])


class PagesTest(unittest.TestCase):
    def head(self, name):
        page = (STATIC / name).read_text(encoding='utf-8')
        head = page.split('</head>', 1)[0]
        # Gespeicherte Auswahl vor dem ersten Zeichnen, sonst blitzt die Seite im falschen Modus auf.
        self.assertIn("localStorage.getItem('rp-mode')", head)
        self.assertLess(head.index("localStorage.getItem('rp-mode')"), head.index('/static/style.css'))
        self.assertLess(head.index('/static/ui-tokens.css'), head.index('/static/style.css'))
        self.assertIn('<script type="module" src="/static/mode.js"></script>', head)
        self.assertNotIn('<style', page)
        self.assertIsNone(re.search(r'style="[^"]*(#|rgb|color)', page))
        return page

    def test_setup_and_reading_pages_are_light_comfortable(self):
        for name in SETUP_PAGES:
            with self.subTest(page=name):
                self.assertIn('<html lang="en" data-mode="light" data-density="comfortable">', self.head(name))

    def test_operator_page_is_dark_compact_by_default(self):
        page = self.head(OPERATOR_PAGE)
        # Ohne data-mode gilt dunkel; der Umschalter setzt das Attribut.
        self.assertIn('<html lang="en" data-density="compact">', page)

    def test_every_page_is_covered(self):
        self.assertEqual({path.name for path in STATIC.glob('*.html')}, {*SETUP_PAGES, OPERATOR_PAGE})

    def test_navigation_is_identical_on_every_page(self):
        for name, current in NAV_PAGES.items():
            with self.subTest(page=name):
                page = (STATIC / name).read_text(encoding='utf-8')
                nav = re.search(r'<nav class="app-nav"[^>]*>(.*?)</nav>', page, re.S).group(1)
                items = re.findall(r'<(a|span) id="[^"]+"(?: href="([^"]+)")?(?: aria-current="page")? data-i18n="([^"]+)"', nav)
                self.assertEqual([(href or current, label) for _, href, label in items], NAVIGATION)
                self.assertEqual([tag for tag, *_ in items].count('span'), 0 if current is None else 1)
                for tag, href, _ in items:
                    self.assertEqual(tag == 'span', not href)

    def test_every_page_header_shows_event_and_connection(self):
        """#85: Auch die Benutzerseite zeigt aktive Veranstaltung und Verbindung im Kopfband."""
        for name in NAV_PAGES:
            with self.subTest(page=name):
                header = re.search(r'<header[^>]*>(.*?)</header>', (STATIC / name).read_text(encoding='utf-8'), re.S).group(1)
                self.assertIn('id="active-event-name"', header)
                self.assertRegex(header, r'class="connection[ "]')

    def test_mode_toggle_has_no_server_state(self):
        source = (STATIC / 'mode.js').read_text(encoding='utf-8')
        self.assertIn("localStorage.setItem('rp-mode', next)", source)
        self.assertNotIn('fetch(', source)
        self.assertNotIn('prefers-color-scheme', source)

    def test_scripts_set_no_colors(self):
        for path in STATIC.glob('*.js'):
            with self.subTest(script=path.name):
                self.assertEqual(COLOR.findall(path.read_text(encoding='utf-8')), [])


class StylesheetTest(unittest.TestCase):
    def test_colors_only_in_token_file_and_domain_colors(self):
        css = (STATIC / 'style.css').read_text(encoding='utf-8')
        # Erlaubt ist nur der benannte Block „Fachfarben“ am Anfang: Ecken rot/blau, Abdunklung hinter Dialogen.
        domain = re.match(r'/\* Fachfarben:.*?(?=^/\* Größensystem)', css, re.S | re.M)
        self.assertIsNotNone(domain)
        self.assertEqual(COLOR.findall(css[domain.end():]), [])
        self.assertEqual(len(COLOR.findall(domain.group())), 3)

    def test_colors_directly_from_tokens(self):
        # Eine Schreibweise (#79): Farben stehen als --rp-Token, keine eigenen Hilfsvariablen.
        css = (STATIC / 'style.css').read_text(encoding='utf-8')
        self.assertEqual(sorted(set(re.findall(r'var\((--(?!rp-)[\w-]+)', css))), [])
        self.assertEqual(re.findall(r'^\s*--[\w-]+\s*:', css, re.M), [])

    def test_one_size_system_for_all_pages(self):
        # Ein Größensystem für alle Seiten (#79): keine Regeln nur für eine Dichte.
        css = (STATIC / 'style.css').read_text(encoding='utf-8')
        self.assertNotIn('[data-density', css)

    def test_no_browser_dialogs(self):
        # Rückfragen sind Dialoge der Seite, nicht confirm(), alert() oder prompt() des Browsers (#79).
        for path in STATIC.glob('*.js'):
            with self.subTest(script=path.name):
                self.assertIsNone(re.search(r'(?<![\w#.\'"-])(confirm|alert|prompt)\(', path.read_text(encoding='utf-8')))

    def test_radius_from_token_and_no_shadows(self):
        css = (STATIC / 'style.css').read_text(encoding='utf-8')
        self.assertEqual(re.findall(r'border-radius:\s*(?!var\(--rp-radius\)|50%|0\b)[^;}]+', css), [])
        self.assertNotIn('box-shadow', css)

if __name__ == '__main__':
    unittest.main()
