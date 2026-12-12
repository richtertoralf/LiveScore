"""livescore --check und --help über den installierten Wrapper: lesend, ohne Geheimnisse."""
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

from livescore.auth import hash_password

ROOT = Path(__file__).resolve().parents[1]
HASH = hash_password('geheim-123')


class CheckTest(unittest.TestCase):
    def setUp(self):
        (ROOT / '.test-artifacts').mkdir(exist_ok=True)
        temp = tempfile.TemporaryDirectory(dir=ROOT / '.test-artifacts')
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.runtime = self.root / 'runtime'
        self.runtime.mkdir()
        shutil.copytree(ROOT / 'livescore', self.runtime / 'livescore', ignore=shutil.ignore_patterns('__pycache__'))
        shutil.copytree(ROOT / 'bin', self.runtime / 'bin')
        shutil.copy2(ROOT / 'VERSION', self.runtime / 'VERSION')
        (self.runtime / '.venv').symlink_to(ROOT / '.venv', target_is_directory=True)
        self.etc = self.root / 'etc'
        self.etc.mkdir()
        self.config = self.etc / 'livescore.yml'
        self.write_config()
        self.write_auth(admin=False, operator=True)
        self.data = self.root / 'data'
        (self.data / 'events').mkdir(parents=True)
        shutil.copy2(ROOT / 'imports/prague-2026.json', self.data / 'events/prague-2026.json')
        (self.data / 'active-event.json').write_text('{"active_event_id": "prague-2026"}\n')
        (self.runtime / 'installation.json').write_text(json.dumps({'config': str(self.config), 'staging_root': None}))

    def write_config(self, auth='  enabled: true\n  file: auth.yml\n'):
        self.config.write_text(f'bind_host: 0.0.0.0\nport: 8730\ndata_dir: ../data\nauth:\n{auth}')

    def write_auth(self, **defaults):
        users = {name: {'role': name, 'password_hash': HASH, 'default_password': flag} for name, flag in defaults.items()}
        (self.etc / 'auth.yml').write_text(json.dumps({'users': users}))

    def run_cli(self, *args):
        return subprocess.run([str(self.runtime / 'bin/livescore'), *map(str, args)],
                              capture_output=True, text=True, timeout=60)

    def check(self, *args):
        result = self.run_cli('--check', *args)
        self.assertNotIn(HASH, result.stdout + result.stderr)
        self.assertNotIn('Traceback', result.stderr)
        return result

    def test_valid_installation_lists_paths_and_login_state(self):
        result = self.check()
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn(f'Konfiguration:       {self.config}\n', result.stdout)
        self.assertIn(f'Veranstaltungsdaten: {self.data}\n', result.stdout)
        self.assertIn(f'Zugangsdaten:        {self.etc / "auth.yml"}\n', result.stdout)
        self.assertIn('Anmeldung:           Startpasswort aktiv (operator)\n', result.stdout)
        self.assertTrue(result.stdout.endswith('Ergebnis: gültig\n'))
        self.assertNotIn('Warnung', result.stdout)

    def test_login_states(self):
        self.write_auth(admin=False, operator=False)
        self.assertIn('Anmeldung:           eingerichtet\n', self.check().stdout)
        self.write_auth(admin=False)
        self.assertIn('eingerichtet; nicht eingerichtet: operator', self.check().stdout)
        (self.etc / 'auth.yml').write_text('users: [')
        result = self.check()
        # A locked login does not stop the service; the check stays valid.
        self.assertEqual(result.returncode, 0)
        self.assertIn('Anmeldung:           gesperrt: auth.yml kein gültiges YAML', result.stdout)

    def test_disabled_login_and_invalid_length_limits_warn(self):
        self.write_config('  enabled: false\n  password_min_length: 40\n  password_max_length: 4\n')
        result = self.check()
        self.assertEqual(result.returncode, 0, result.stdout)
        self.assertIn('Anmeldung:           abgeschaltet', result.stdout)
        self.assertIn('Warnung: Anmeldung abgeschaltet (auth.enabled: false)', result.stdout)
        self.assertIn('Warnung: Ungültige Längengrenzen in livescore.yml', result.stdout)
        self.assertIn('Verwendet werden', result.stdout)

    def test_missing_or_unreadable_configuration_is_a_technical_error(self):
        result = self.check(self.root / 'fehlt.yml')
        self.assertEqual(result.returncode, 1)
        self.assertIn(f'Fehler: {self.root / "fehlt.yml"}: fehlt.', result.stdout)
        if os.geteuid() != 0:
            self.config.chmod(0)
            self.addCleanup(self.config.chmod, 0o644)
            result = self.check()
            self.assertEqual(result.returncode, 1)
            self.assertIn('ohne Leserecht. Vollständig: sudo livescore --check', result.stdout)

    def test_invalid_configuration_names_field_without_value(self):
        self.config.write_text('bind_host: 0.0.0.0\nport: geheimer-wert\n')
        result = self.check()
        self.assertEqual(result.returncode, 2)
        self.assertIn(f'Ungültig: {self.config}: port:', result.stdout)
        self.assertNotIn('geheimer-wert', result.stdout)
        self.config.write_text('port: [\n')
        result = self.check()
        self.assertEqual(result.returncode, 2)
        self.assertIn('kein gültiges YAML (Zeile 2)', result.stdout)

    def test_invalid_event_data_names_the_file(self):
        event = self.data / 'events/prague-2026.json'
        state = json.loads(event.read_text())
        state['matches'][0]['status'] = 'geheim-ungültig'
        event.write_text(json.dumps(state))
        result = self.check()
        self.assertEqual(result.returncode, 2)
        self.assertIn(f'Ungültig: {event}: matches.0.status', result.stdout)
        self.assertNotIn('geheim-ungültig', result.stdout)
        # Paths and login state are still reported.
        self.assertIn('Anmeldung:', result.stdout)
        event.write_text(json.dumps({**state, 'matches': []}))
        (self.data / 'active-event.json').write_text('{"active_event_id": "fehlt"}\n')
        result = self.check()
        self.assertEqual(result.returncode, 2)
        self.assertIn(f'Ungültig: {self.data / "active-event.json"}: Aktive Veranstaltung fehlt.', result.stdout)

    def test_explicit_file_wins_over_installed_configuration(self):
        other = self.etc / 'andere.yml'
        other.write_text('bind_host: 127.0.0.1\nport: 1\ndata_dir: leer\nauth:\n  enabled: false\n')
        result = self.check(other)
        self.assertEqual(result.returncode, 0, result.stdout)
        self.assertIn(f'Konfiguration:       {other}\n', result.stdout)

    def test_check_writes_nothing(self):
        before = {p: p.stat().st_mtime_ns for p in self.root.rglob('*') if '.venv' not in p.parts}
        self.assertEqual(self.check().returncode, 0)
        self.assertEqual({p: p.stat().st_mtime_ns for p in self.root.rglob('*') if '.venv' not in p.parts}, before)

    def test_unknown_argument(self):
        self.assertEqual(self.check('--extra').returncode, 2)

    def test_help_lists_all_commands_without_server(self):
        (self.runtime / '.venv').unlink()  # Help needs only the standard library.
        for option in ('--help', '-h'):
            result = self.run_cli(option)
            self.assertEqual(result.returncode, 0, result.stderr)
            for command in ('--version', '--status', '--check [DATEI]', '--upgrade [--source PFAD]',
                            '--uninstall [--purge [--yes]]', '--reset-admin-password [operator]'):
                self.assertIn(command, result.stdout)


if __name__ == '__main__':
    unittest.main()
