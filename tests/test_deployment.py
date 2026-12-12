"""Real staged lifecycle with shared test venv; no systemd or host writes."""
import asyncio
import io
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest
from unittest.mock import patch

from fastapi.testclient import TestClient
from livescore.app import create_app
from livescore.auth import Auth, PasswordChange, verify_password
from livescore.bootstrap import inspect_config, seed_if_empty
from livescore.config import load_config
from livescore.storage import load, save, FileLease
from livescore.profiles import ProfileEntry, ProfileLibrary, save_library
from tools import deploy
from tools.deploy import Deployment, MARKER, RUNTIME, FILES, atomic_text

ROOT = Path(__file__).resolve().parents[1]
ARTIFACTS = ROOT / '.test-artifacts'
VERSION = (ROOT / 'VERSION').read_text().strip()
UNKNOWN = {'commit': None, 'branch': None, 'dirty': None}


class DeploymentTest(unittest.TestCase):
    def setUp(self):
        ARTIFACTS.mkdir(exist_ok=True)
        self.temp = tempfile.TemporaryDirectory(dir=ARTIFACTS)
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.deployment = Deployment(self.root)
        self.addCleanup(patch.stopall)
        # Network/venv creation is separately exercised by the full staged smoke.
        # Everything after build (validation, seed, swap, backup, rollback) is real.
        patch.object(self.deployment, 'build', side_effect=self.build).start()
        # Independent of whether the developer checkout is clean right now.
        self.source_state = patch.object(deploy, 'source_state', return_value=UNKNOWN).start()

    def build(self, source):
        d = self.deployment
        d.mark(d.prefix)
        (d.prefix / 'releases').mkdir(exist_ok=True)
        target = Path(tempfile.mkdtemp(dir=d.prefix / 'releases'))
        for name in RUNTIME:
            shutil.copytree(ROOT / name, target / name, ignore=shutil.ignore_patterns('__pycache__'))
        for name in FILES:
            shutil.copy2(ROOT / name, target / name)
        (target / '.venv').symlink_to(ROOT / '.venv', target_is_directory=True)
        (target / 'installation.json').write_text(json.dumps(dict(config=str(d.config_file),staging_root=str(self.root))))
        return target

    def install(self):
        self.deployment.preflight()
        with self.deployment.lock():
            self.deployment.deploy(ROOT)
        return load_config(self.deployment.config_file)

    def snapshot(self):
        return {str(p.relative_to(self.root)): p.read_bytes()
                for folder in (self.deployment.config, self.deployment.state / 'data')
                for p in folder.rglob('*') if p.is_file() and not p.name.endswith('.lock')}

    def test_fresh_seed_wrapper_and_server(self):
        config = self.install()
        self.assertEqual((self.deployment.current / 'LICENSE').read_bytes(), (ROOT / 'LICENSE').read_bytes())
        self.assertEqual(len(ProfileLibrary.model_validate_json((config.data_dir/'sport-profiles.json').read_bytes()).profiles),7)
        expected = load(ROOT / 'imports/prague-2026.json')
        self.assertEqual(load(config.data_dir / 'events/prague-2026.json'), expected)
        self.assertEqual((len(expected.matches), len(expected.participants), len(expected.referees)), (14,6,6))
        result = subprocess.run([self.deployment.cli,'--version'], capture_output=True,text=True,check=True)
        self.assertTrue(result.stdout.startswith(f'LiveScore {VERSION} (commit unbekannt'), result.stdout)
        with TestClient(create_app(data_dir=config.data_dir,auth_config=config.auth)) as client:
            self.assertEqual(client.get('/api/version').json(), {'version':VERSION})
            self.assertEqual(client.get('/api/v1/live').status_code,200)
            catalog = client.app.state.service
            self.assertEqual(catalog.selection.active_event_id,'prague-2026')
            self.assertEqual(len(catalog.state.matches),14)
            # Je eigenes Zufallspasswort statt Benutzername als Startpasswort (#18).
            for name in ('admin','operator'):
                user = client.app.state.auth.credentials.users[name]
                self.assertFalse(verify_password(name,user.password_hash))
                self.assertFalse(user.default_password)
        self.assertTrue(config.auth.file.exists())
        self.assertEqual(config.auth.file.stat().st_mode & 0o777,0o600)

    def test_upgrade_preserves_config_passwords_active_event_and_scores(self):
        config = self.install()
        auth = Auth(config.auth)
        session = auth.session(auth.new_session('admin'))
        password = 'Changed deployment password!'
        self.assertIsNone(asyncio.run(auth.change_password(session,PasswordChange(
            username='admin',password=password,repeat=password))))
        state = load(config.data_dir / 'events/prague-2026.json')
        state.event.name = 'Edited tournament'
        # A second active event demonstrates that upgrades never reselect Prague.
        save(config.data_dir / 'events/other.json',state)
        selection = config.data_dir / 'active-event.json'
        data = json.loads(selection.read_text()); data['active_event_id']='other'
        selection.write_text(json.dumps(data))
        self.deployment.config_file.write_text(self.deployment.config_file.read_text().replace('8730','18730'))
        save_library(config.data_dir / 'sport-profiles.json', ProfileLibrary(revision=1, profiles=[
            ProfileEntry(id='prague',profile=state.event.sport_profile)]))
        before = self.snapshot()
        old = self.deployment.current.resolve()
        # Exercise the actual version transition used by the installed CLI.
        (old / 'VERSION').write_text('0.2.1\n')
        with self.deployment.lock():
            self.deployment.deploy(ROOT,upgrade=True)
        self.assertNotEqual(self.deployment.current.resolve(),old)
        self.assertTrue(old.exists())
        after=self.snapshot()
        key=str((config.data_dir/'sport-profiles.json').relative_to(self.root))
        self.assertEqual({k:v for k,v in after.items() if k!=key},{k:v for k,v in before.items() if k!=key})
        library=ProfileLibrary.model_validate_json(after[key])
        self.assertEqual(len(library.profiles),8)
        self.assertEqual(library.profiles[0].id,'prague')
        self.assertEqual(library.profiles[0].profile,state.event.sport_profile)
        # A second upgrade preserves customized defaults, deleted defaults and new profiles exactly.
        library.profiles[1].profile.translations['de'].name='Eigene Bezeichnung'
        library.profiles.pop(2)
        save_library(config.data_dir/'sport-profiles.json',library)
        repeated=self.snapshot()
        with self.deployment.lock():self.deployment.deploy(ROOT,upgrade=True)
        self.assertEqual(self.snapshot(),repeated)
        self.assertEqual((self.deployment.current / 'VERSION').read_text(),f'{VERSION}\n')
        auth = Auth(config.auth)
        self.assertTrue(verify_password(password,auth.credentials.users['admin'].password_hash))
        self.assertFalse(verify_password('admin',auth.credentials.users['admin'].password_hash))
        self.assertEqual(json.loads(selection.read_text())['active_event_id'],'other')
        self.assertEqual(len(list((self.deployment.state / 'backups').iterdir())),2)

    def test_reinstall_refuses_and_uninstall_retains_then_reinstall_preserves(self):
        config = self.install()
        Auth(config.auth)
        before = self.snapshot()
        with self.assertRaisesRegex(RuntimeError,'Bereits installiert'):
            self.deployment.deploy(ROOT)
        self.deployment.uninstall()
        self.assertEqual(self.snapshot(),before)
        self.assertFalse(self.deployment.cli.exists())
        self.assertFalse(self.deployment.prefix.exists())
        self.install()
        self.assertEqual(self.snapshot(),before)
        self.deployment.uninstall(purge=True, yes=True)
        self.assertFalse(self.deployment.config.exists())
        self.assertFalse(self.deployment.state.exists())

    def test_successful_upgrades_keep_the_three_newest_backups(self):
        self.install()
        backups = self.deployment.state / 'backups'
        # Foreign entries in backups/ are never touched.
        backups.mkdir(parents=True, exist_ok=True)
        (backups / 'eigene-sicherung').mkdir(); (backups / 'notiz.txt').write_text('x')
        for _ in range(4):
            with self.deployment.lock(), patch('sys.stdout', new=io.StringIO()) as out:
                self.deployment.deploy(ROOT, upgrade=True)
        kept = sorted(p.name for p in backups.glob('before-*'))
        self.assertEqual(len(kept), 3)
        self.assertIn('Alte Sicherung gelöscht: before-', out.getvalue())
        self.assertTrue((backups / 'eigene-sicherung').is_dir() and (backups / 'notiz.txt').is_file())
        # Each kept backup still holds config and data for the way back.
        for name in kept:
            self.assertTrue((backups / name / 'config/livescore.yml').is_file())
            self.assertTrue((backups / name / 'data').is_dir())

    def test_failed_upgrade_prunes_no_backups(self):
        self.install()
        backups = self.deployment.state / 'backups'
        backups.mkdir(parents=True, exist_ok=True)
        for stamp in ('20260101-000000', '20260102-000000', '20260103-000000'):
            (backups / f'before-{stamp}-0000000a').mkdir()
        with patch.object(self.deployment, 'active', return_value=True), \
             patch.object(self.deployment, 'health', side_effect=RuntimeError('simulated start failure')), \
             patch('sys.stderr', new=io.StringIO()):
            with self.assertRaisesRegex(RuntimeError, 'simulated'):
                self.deployment.deploy(ROOT, upgrade=True)
        # Three old ones plus the backup of the failed attempt.
        self.assertEqual(len(list(backups.glob('before-*'))), 4)

    def test_remote_upgrade_stays_on_the_installed_branch(self):
        self.install()
        runtime = self.deployment.current.resolve()
        receipt = json.loads((runtime / 'installation.json').read_text())
        for branch, expected, notice in (('feature/x', 'feature/x', False), (None, 'main', True)):
            with self.subTest(branch=branch):
                (runtime / 'installation.json').write_text(json.dumps({**receipt, 'branch': branch}))
                asked = []
                def fake_clone(target, branch):
                    asked.append(branch)
                    raise RuntimeError('stop after branch choice')
                with patch.object(deploy, 'clone', side_effect=fake_clone), \
                     patch('sys.argv', ['deploy.py', 'upgrade', '--staging-root', str(self.root)]), \
                     patch('sys.stdout', new=io.StringIO()) as out, patch('sys.stderr', new=io.StringIO()):
                    self.assertEqual(deploy.main(), 1)
                self.assertEqual(asked, [expected])
                self.assertEqual('Branch der Installation unbekannt, verwende main.' in out.getvalue(), notice)
                self.assertIn(f'Lade GitHub/{expected}.', out.getvalue())
                self.assertEqual(self.deployment.current.resolve(), runtime)

    def test_purge_asks_and_changes_nothing_without_confirmation(self):
        config = self.install(); Auth(config.auth)
        before = self.snapshot()
        cases = (('n', 'Abgebrochen'), ('', 'Abgebrochen'), (None, 'Terminal oder --yes'))
        for answer, message in cases:
            with self.subTest(answer=answer), \
                 patch.object(deploy.sys.stdin, 'isatty', return_value=answer is not None), \
                 patch('builtins.input', return_value=answer or '') as ask, \
                 patch('sys.stdout', new=io.StringIO()) as out:
                with self.assertRaisesRegex(RuntimeError, message):
                    self.deployment.uninstall(purge=True)
                # Paths are named before the question; nothing is removed or stopped.
                self.assertIn(str(self.deployment.state), out.getvalue())
                self.assertEqual(ask.called, answer is not None)
                self.assertEqual(self.snapshot(), before)
                self.assertTrue(self.deployment.cli.exists() and self.deployment.current.exists())
        with patch.object(deploy.sys.stdin, 'isatty', return_value=True), \
             patch('builtins.input', return_value='j'), patch('sys.stdout', new=io.StringIO()):
            self.deployment.uninstall(purge=True)
        self.assertFalse(self.deployment.config.exists() or self.deployment.state.exists())

    def test_purge_removes_only_the_account_the_installer_created(self):
        for marked in (True, False):
            with self.subTest(marked=marked):
                self.install()
                if marked:
                    atomic_text(self.deployment.state / deploy.ACCOUNT_MARKER, 'livescore\n')
                with patch.object(Deployment, 'userdel') as userdel, patch('sys.stdout', new=io.StringIO()):
                    self.deployment.uninstall(purge=True, yes=True)
                self.assertEqual(userdel.called, marked)
                self.assertFalse(self.deployment.state.exists())

    def test_account_creation_is_marked_but_an_existing_account_is_not(self):
        d = self.deployment
        d.state.mkdir(parents=True); d.config.mkdir(parents=True)
        user = type('User', (), dict(pw_dir=str(d.state), pw_shell='/usr/sbin/nologin', pw_uid=os.getuid(), pw_gid=os.getgid()))
        with patch.object(d, 'staging', None), patch.object(deploy, 'run') as run, \
             patch.object(deploy.pwd, 'getpwnam', side_effect=[KeyError('livescore'), user]):
            d.account()
        self.assertEqual(run.call_args.args[0], 'useradd')
        self.assertTrue((d.state / deploy.ACCOUNT_MARKER).is_file())
        (d.state / deploy.ACCOUNT_MARKER).unlink()
        with patch.object(d, 'staging', None), patch.object(deploy, 'run') as run, \
             patch.object(deploy.pwd, 'getpwnam', return_value=user):
            d.account()
        run.assert_not_called()
        self.assertFalse((d.state / deploy.ACCOUNT_MARKER).exists())

    def test_failure_after_swap_restores_code_unit_and_data(self):
        config=self.install(); Auth(config.auth)
        save_library(config.data_dir/'sport-profiles.json',ProfileLibrary())
        before=self.snapshot(); old=self.deployment.current.resolve()
        unit=self.deployment.unit.read_bytes()
        with patch.object(self.deployment,'active',return_value=True), \
             patch.object(self.deployment,'health',side_effect=RuntimeError('simulated start failure')):
            with self.assertRaisesRegex(RuntimeError,'simulated'):
                self.deployment.deploy(ROOT,upgrade=True)
        self.assertEqual(self.deployment.current.resolve(),old)
        self.assertEqual(self.deployment.unit.read_bytes(),unit)
        self.assertEqual(self.snapshot(),before)
        self.assertEqual(len(list((self.deployment.prefix / 'releases').iterdir())),1)

    def test_build_failure_does_not_touch_runtime(self):
        self.install(); old=self.deployment.current.resolve(); before=self.snapshot()
        with patch.object(self.deployment,'build',side_effect=RuntimeError('dependency failure')):
            with self.assertRaises(RuntimeError): self.deployment.deploy(ROOT,upgrade=True)
        self.assertEqual(self.deployment.current.resolve(),old)
        self.assertEqual(self.snapshot(),before)

    def test_invalid_auth_upgrade_keeps_file_and_only_locks_login(self):
        config=self.install(); config.auth.file.write_text('invalid: config')
        old=self.deployment.current.resolve(); before=self.snapshot()
        with patch('sys.stdout',new_callable=io.StringIO) as output:
            self.deployment.deploy(ROOT,upgrade=True)
        self.assertIn('Anmeldung gesperrt: auth.yml',output.getvalue())
        self.assertEqual(self.snapshot(),before)
        self.assertNotEqual(self.deployment.current.resolve(),old)

    def test_missing_auth_upgrade_never_generates_initial_passwords(self):
        config=self.install()
        config.auth.file.unlink()
        old=self.deployment.current.resolve()
        with patch('sys.stdout',new_callable=io.StringIO) as output:
            self.deployment.deploy(ROOT,upgrade=True)
        self.assertIn('sudo livescore --reset-admin-password',output.getvalue())
        self.assertFalse(config.auth.file.exists())
        self.assertNotEqual(self.deployment.current.resolve(),old)

    def test_service_stop_restart_and_rollback_sequence(self):
        config=self.install(); Auth(config.auth)
        old=self.deployment.current.resolve()
        calls=[]
        def control(*args):
            calls.append(args)
            if args[0]=='restart':raise RuntimeError('restart failed')
        with patch.object(self.deployment,'active',return_value=True), patch.object(self.deployment,'systemctl',side_effect=control):
            with self.assertRaisesRegex(RuntimeError,'restart failed'):
                self.deployment.deploy(ROOT,upgrade=True)
        self.assertEqual(calls,[('stop','livescore.service'),('daemon-reload',),('restart','livescore.service'),
                                ('stop','livescore.service'),('daemon-reload',),('start','livescore.service')])
        self.assertEqual(self.deployment.current.resolve(),old)

    def test_failed_service_control_during_rollback_still_restores_code(self):
        config=self.install(); Auth(config.auth)
        old=self.deployment.current.resolve()
        calls=[]
        def control(*args):
            calls.append(args[0])
            # The first stop succeeds; restart and the rollback stop fail.
            if args[0]=='restart' or (args[0]=='stop' and 'restart' in calls):
                raise RuntimeError('service control unavailable')
        with patch.object(self.deployment,'active',return_value=True), \
             patch.object(self.deployment,'systemctl',side_effect=control):
            with self.assertRaisesRegex(RuntimeError,'service control unavailable'):
                self.deployment.deploy(ROOT,upgrade=True)
        self.assertEqual(self.deployment.current.resolve(),old)

    def test_same_clean_commit_is_a_no_op_and_new_commit_is_installed(self):
        config=self.install(); Auth(config.auth)
        clean={'commit':'a'*40,'branch':'main','dirty':False}
        self.source_state.return_value=clean
        with self.deployment.lock(): self.deployment.deploy(ROOT,upgrade=True)
        receipt=json.loads((self.deployment.current/'installation.json').read_text())
        self.assertEqual({k:receipt[k] for k in clean},clean)
        self.assertEqual(receipt['config'],str(self.deployment.config_file))
        current=self.deployment.current.resolve(); backups=list((self.deployment.state/'backups').iterdir())
        calls=[]
        with patch.object(self.deployment,'active',return_value=True), \
             patch.object(self.deployment,'systemctl',side_effect=lambda *a: calls.append(a)):
            with self.deployment.lock(): self.deployment.deploy(ROOT,upgrade=True)
        self.assertEqual(calls,[])
        self.assertEqual(self.deployment.current.resolve(),current)
        self.assertEqual(list((self.deployment.state/'backups').iterdir()),backups)
        for state in ({**clean,'commit':'b'*40}, {**clean,'dirty':True}):
            with self.subTest(state=state):
                self.source_state.return_value=state
                with self.deployment.lock(): self.deployment.deploy(ROOT,upgrade=True)
                self.assertNotEqual(self.deployment.current.resolve(),current)
                current=self.deployment.current.resolve()
        self.assertEqual(json.loads((current/'installation.json').read_text())['dirty'],True)

    def test_upgrade_keeps_a_stopped_service_stopped(self):
        config=self.install(); Auth(config.auth)
        calls=[]
        with patch.object(self.deployment,'active',return_value=False), \
             patch.object(self.deployment,'systemctl',side_effect=lambda *a: calls.append(a)), \
             patch.object(self.deployment,'health',side_effect=AssertionError('no start, no health check')):
            with self.deployment.lock(): self.deployment.deploy(ROOT,upgrade=True)
        self.assertEqual(calls,[('daemon-reload',)])

    def test_foreign_paths_and_symlinks_refused(self):
        d=self.deployment
        d.config.mkdir(parents=True); (d.config/'foreign.yml').write_text('keep')
        with self.assertRaises(RuntimeError): d.preflight()
        shutil.rmtree(d.config); d.config.symlink_to(ROOT/'config',target_is_directory=True)
        with self.assertRaises(RuntimeError): d.preflight()

    def test_deploy_lock(self):
        with self.deployment.lock():
            with self.assertRaises(RuntimeError):
                with Deployment(self.root).lock(): pass


class SeedTest(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory(dir=ARTIFACTS)
        self.addCleanup(self.temp.cleanup)
        self.root=Path(self.temp.name)
        self.config=self.root/'server.yml'
        self.config.write_text('bind_host: 127.0.0.1\nport: 8730\ndata_dir: data\n')
        self.data=self.root/'data'
        self.seed=ROOT/'imports/prague-2026.json'

    def test_seed_only_when_no_state_exists_including_legacy_or_empty_catalog(self):
        for name,content in [('tournament.json',self.seed.read_text()),('active-event.json','{"active_event_id":null}'),('unknown.txt','keep')]:
            with self.subTest(name=name):
                self.data.mkdir(exist_ok=True)
                (self.data/name).write_text(content)
                self.assertFalse(seed_if_empty(self.config,self.seed))
                self.assertEqual((self.data/name).read_text(),content)
                shutil.rmtree(self.data)
        self.data.mkdir(); (self.data/'tournament.json.lock').touch()
        self.assertTrue(seed_if_empty(self.config,self.seed))
        # Der Seed bleibt als Importdatei für „Zurücksetzen“ erhalten.
        self.assertEqual(load(self.data/'imports/prague-2026.json'),load(self.seed))
        self.assertFalse(seed_if_empty(self.config,self.seed))

    def test_seed_failure_cleans_its_partial_write_and_lock_excludes_server(self):
        with patch('livescore.bootstrap.save_selection',side_effect=OSError('disk full')):
            with self.assertRaises(OSError): seed_if_empty(self.config,self.seed)
        self.assertFalse((self.data/'events/prague-2026.json').exists())
        self.assertFalse((self.data/'imports/prague-2026.json').exists())
        lease=FileLease(self.data/'active-event.json');lease.acquire()
        try:
            with self.assertRaises(RuntimeError): seed_if_empty(self.config,self.seed)
        finally: lease.release()
        self.assertTrue(seed_if_empty(self.config,self.seed))


# Fake git records the public download environment without asking for secrets.
FAKE_GIT = """#!/bin/sh
{
  printf 'args=%s\\n' "$*"
  printf 'prompt=%s\\n' "$GIT_TERMINAL_PROMPT"
  printf 'askpass=%s\\n' "$GIT_ASKPASS"
  printf 'ssh_askpass=%s\\n' "$SSH_ASKPASS"
  printf 'user=%s\\n' "$LIVESCORE_GIT_USERNAME"
  printf 'token=%s\\n' "$LIVESCORE_GIT_TOKEN"
} > "$FAKE_GIT_LOG"
exit "$FAKE_GIT_EXIT"
"""


class CloneTest(unittest.TestCase):
    TOKEN = 'ghp_SECRET-token-123'

    def setUp(self):
        ARTIFACTS.mkdir(exist_ok=True)
        self.temp = tempfile.TemporaryDirectory(dir=ARTIFACTS)
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        (self.root/'bin').mkdir(); git = self.root/'bin/git'
        git.write_text(FAKE_GIT); git.chmod(0o755)
        self.log = self.root/'git.log'
        self.download = self.root/'download'; self.download.mkdir()
        environment = dict(PATH=f"{self.root/'bin'}:{os.environ['PATH']}", FAKE_GIT_LOG=str(self.log), FAKE_GIT_EXIT='0')
        patch.dict(os.environ, environment).start()
        self.addCleanup(patch.stopall)

    def clone(self):
        deploy.clone(self.download/'source')

    def seen(self):
        return dict(line.split('=', 1) for line in self.log.read_text().splitlines())

    def test_public_clone_never_prompts_or_passes_inherited_credentials(self):
        with patch.dict(os.environ, {'LIVESCORE_GIT_USERNAME': 'octo',
                                     'LIVESCORE_GIT_TOKEN': self.TOKEN,
                                     'GIT_ASKPASS': '/unexpected/helper'}):
            with patch('builtins.input', side_effect=AssertionError('unexpected prompt')):
                self.clone()
        seen = self.seen()
        self.assertEqual(seen['args'], f'-c credential.helper= clone --depth 1 --branch main -- {deploy.REPOSITORY} {self.download/"source"}')
        self.assertEqual((seen['prompt'], seen['user'], seen['token']), ('0', '', ''))
        self.assertEqual((seen['askpass'], seen['ssh_askpass']), ('/bin/false', '/bin/false'))
        self.assertNotIn(self.TOKEN, self.log.read_text())
        self.assertEqual(list(self.download.iterdir()), [])

    def test_clone_uses_the_given_branch(self):
        deploy.clone(self.download/'source', 'feature/x')
        self.assertEqual(self.seen()['args'], f'-c credential.helper= clone --depth 1 --branch feature/x -- {deploy.REPOSITORY} {self.download/"source"}')

    def test_missing_branch_aborts_before_download(self):
        os.environ['FAKE_GIT_EXIT'] = '2'  # git ls-remote --exit-code: branch not found
        with self.assertRaisesRegex(RuntimeError, r'^Branch weg gibt es auf GitHub nicht \(mehr\)\. Nichts geändert\.'):
            deploy.clone(self.download/'source', 'weg')
        self.assertEqual(self.seen()['args'], f'-c credential.helper= ls-remote --exit-code --heads -- {deploy.REPOSITORY} refs/heads/weg')
        self.assertEqual(list(self.download.iterdir()), [])

    def test_git_errors_report_exit_code_without_claiming_an_auth_failure(self):
        for code in ('128', '1'):
            with self.subTest(code=code):
                os.environ['FAKE_GIT_EXIT'] = code
                with self.assertRaises(RuntimeError) as error:
                    self.clone()
                self.assertEqual(str(error.exception), f'GitHub-Download fehlgeschlagen (git-Exitcode {code}).')
                self.assertEqual(list(self.download.iterdir()), [])

    def test_impossible_operation_fails_before_download_and_download_is_removed(self):
        staging = self.root/'staging'
        asked = []
        def fake_clone(target, **kwargs):
            asked.append(target); target.mkdir(); (target/'VERSION').write_text('bad')
        with patch.object(deploy, 'clone', side_effect=fake_clone):
            with patch('sys.argv', ['deploy.py', 'upgrade', '--staging-root', str(staging)]):
                self.assertEqual(deploy.main(), 1)
            self.assertEqual(asked, [])
            with patch('sys.argv', ['deploy.py', 'install', '--staging-root', str(staging)]):
                self.assertEqual(deploy.main(), 1)  # ungültige VERSION im Klon
        self.assertEqual(len(asked), 1)
        self.assertFalse(asked[0].exists())
        self.assertEqual([p.name for p in (staging/'opt/livescore').iterdir()], [MARKER])
