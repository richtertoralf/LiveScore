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
SETUP_PAGES = ('events.html', 'config.html', 'users.html')
COLOR = re.compile(r'#[0-9a-fA-F]{3,8}\b|rgba?\(|hsla?\(')


class TokenFileTest(unittest.TestCase):
    def test_copy_is_unchanged(self):
        data = (STATIC / 'ui-tokens.css').read_bytes()
        self.assertEqual(hashlib.sha256(data).hexdigest(), TOKENS_SHA256)
        self.assertIn(f'Version {TOKENS_VERSION}', data.decode('utf-8').splitlines()[0])


class SetupPagesTest(unittest.TestCase):
    def test_light_comfortable_with_mode_toggle(self):
        for name in SETUP_PAGES:
            with self.subTest(page=name):
                page = (STATIC / name).read_text(encoding='utf-8')
                self.assertIn('<html lang="en" data-mode="light" data-density="comfortable">', page)
                head = page.split('</head>', 1)[0]
                # Gespeicherte Auswahl vor dem ersten Zeichnen, sonst blitzt die Seite im falschen Modus auf.
                self.assertIn("localStorage.getItem('rp-mode')", head)
                self.assertLess(head.index("localStorage.getItem('rp-mode')"), head.index('/static/style.css'))
                self.assertLess(head.index('/static/ui-tokens.css'), head.index('/static/style.css'))
                self.assertIn('<script type="module" src="/static/mode.js"></script>', head)
                self.assertNotIn('<style', page)

    def test_mode_toggle_has_no_server_state(self):
        source = (STATIC / 'mode.js').read_text(encoding='utf-8')
        self.assertIn("localStorage.setItem('rp-mode', next)", source)
        self.assertNotIn('fetch(', source)
        self.assertNotIn('prefers-color-scheme', source)


class StylesheetTest(unittest.TestCase):
    def test_colors_only_in_variables_and_domain_colors(self):
        css = (STATIC / 'style.css').read_text(encoding='utf-8')
        # Erlaubt: der :root-Block mit den Werten der Bedienung (bis Stufe 2) und der Block „Fachfarben“.
        root = re.search(r'^:root \{.*?^\}', css, re.S | re.M)
        domain = re.search(r'^/\* Fachfarben:.*?(?=^\* \{)', css, re.S | re.M)
        rest = css[:root.start()] + css[root.end():domain.start()] + css[domain.end():]
        self.assertEqual(COLOR.findall(rest), [])
        self.assertEqual(len(COLOR.findall(domain.group())), 3)


if __name__ == '__main__':
    unittest.main()
