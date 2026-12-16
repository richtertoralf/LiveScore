"""Installer-Prüfung und Veranstaltungsseed; gemeinsame Standardprofil-Bereitstellung."""
import argparse
from contextlib import ExitStack
import json
import os
from pathlib import Path
import sys

import yaml

from .auth import USERS, parse_credentials, unusable_reason
from .catalog import Selection, save_selection
from .config import load_config
from .models import State
from .profiles import ProfileLibrary, provision_profiles
from .storage import FileLease, load, save


def auth_state(config):
    """Nur lesen: Eine unbrauchbare Kontendatei sperrt die Anmeldung, nicht den Dienst."""
    if not config.auth.enabled:
        return 'abgeschaltet'
    try:
        credentials, _ = parse_credentials(config.auth.file.read_text(encoding='utf-8'))
    except (OSError, ValueError, yaml.YAMLError) as error:
        return f'gesperrt: {config.auth.file.name} {unusable_reason(error)}'
    defaults = [name for name, user in credentials.users.items() if user.default_password]
    state = f"Startpasswort aktiv ({', '.join(defaults)})" if defaults else 'eingerichtet'
    missing = [name for name in USERS if name not in credentials.users]
    return state + (f"; nicht eingerichtet: {', '.join(missing)}" if missing else '')


def reader_auth_state(config):
    """auth_state für lesende Befehle: Fehlendes Leserecht des Aufrufers ist keine Sperre."""
    file = config.auth.file
    if config.auth.enabled and file.exists() and not os.access(file, os.R_OK):
        return 'ohne Leserecht nicht prüfbar'
    return auth_state(config)


def checked(path, read):
    """Ein Fehler nennt die betroffene Datei als Notiz, ohne ihren Inhalt."""
    try:
        return read(path)
    except (OSError, ValueError, yaml.YAMLError) as error:
        error.add_note(str(path))
        raise


def invalid(path, message):
    error = ValueError(message)
    error.add_note(str(path))
    raise error


def inspect_config(path):
    config = checked(path, load_config)
    for event in sorted((config.data_dir / 'events').glob('*.json')):
        checked(event, load)
    library = config.data_dir / 'sport-profiles.json'
    if library.is_symlink():
        invalid(library, 'Profilbibliothek darf kein symbolischer Link sein.')
    if library.exists():
        checked(library, lambda p: ProfileLibrary.model_validate_json(p.read_text(encoding='utf-8')))
    legacy = config.data_file or config.data_dir / 'tournament.json'
    if legacy.exists():
        checked(legacy, load)
    selection = config.data_dir / 'active-event.json'
    if selection.exists():
        chosen = checked(selection, lambda p: Selection.model_validate_json(p.read_text()))
        if chosen.active_event_id and not (config.data_dir / 'events' / f'{chosen.active_event_id}.json').is_file():
            invalid(selection, 'Aktive Veranstaltung fehlt.')
    return config


def seed_if_empty(config_path, source):
    config = inspect_config(config_path)
    state = State.model_validate_json(source.read_text(encoding='utf-8'))
    if state.event is None:
        raise ValueError('Seed enthält keine Veranstaltung.')
    directory = config.data_dir
    with ExitStack() as stack:
        for path in (directory / 'active-event.json', config.data_file or directory / 'tournament.json'):
            lease = FileLease(path)
            lease.acquire()
            stack.callback(lease.release)
        # Even an empty saved catalog or unknown file is existing runtime data.
        if any(p.is_file() and not p.name.endswith('.lock') for p in directory.rglob('*')):
            return False
        target = directory / 'events' / f'{source.stem}.json'
        # Kopie der Seed-Datei als Grundlage für „Zurücksetzen“ (wie beim GUI-Import).
        original = directory / 'imports' / f'{source.stem}.json'
        selection = directory / 'active-event.json'
        # Selection validates the filename before any write.
        chosen = Selection(active_event_id=source.stem)
        save(target, state)
        try:
            save(original, state)
            save_selection(selection, chosen)
        except BaseException:
            target.unlink()
            original.unlink(missing_ok=True)
            raise
        return True


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--config', required=True, type=Path)
    parser.add_argument('--seed', type=Path)
    parser.add_argument('--profiles', action='store_true')
    args = parser.parse_args()
    try:
        if args.profiles:
            config = inspect_config(args.config)
            with ExitStack() as stack:
                for path in (config.data_dir / 'active-event.json', config.data_file or config.data_dir / 'tournament.json'):
                    lease = FileLease(path); lease.acquire(); stack.callback(lease.release)
                added = []
                provision_profiles(config.data_dir / 'sport-profiles.json', added)
            # Kurz je Profil, etwa „standard-boxing: 25 Felder, 8 Ergebnisarten, 2 Funktionen“.
            names = dict(fields='Felder', result_methods='Ergebnisarten', official_roles='Funktionen')
            counts = {}
            for profile, key, _ in added:
                counts.setdefault(profile, {}).setdefault(key, 0)
                counts[profile][key] += 1
            summary = '; '.join(f'{profile}: ' + ', '.join(f'{n} {names[key]}' for key, n in keys.items())
                                for profile, keys in counts.items())
            print('Standardprofile bereitgestellt.' + (f' Ergänzt: {summary}.' if summary else ''))
        elif args.seed:
            print('Prag vorbereitet.' if seed_if_empty(args.config, args.seed) else 'Vorhandene Daten unverändert.')
        else:
            config = inspect_config(args.config)
            print(json.dumps(dict(bind_host=config.bind_host, port=config.port,
                                 data_dir=str(config.data_dir), auth_file=str(config.auth.file),
                                 auth_enabled=config.auth.enabled, auth_state=auth_state(config))))
    except (ValueError, OSError, RuntimeError, yaml.YAMLError):
        print('Config/Auth/Veranstaltungsdaten ungültig oder gesperrt; unverändert abgebrochen.', file=sys.stderr)
        raise SystemExit(1)


if __name__ == '__main__':
    main()
