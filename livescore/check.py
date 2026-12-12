"""Lesende Prüfung für `livescore --check [DATEI]` (#6).

Prüft Konfiguration, Veranstaltungsdaten, Profilbibliothek und aktive
Veranstaltung mit denselben Parsern wie Server und Upgrade. Verändert keine
Dateien, startet keinen Server und gibt keine Geheimnisse oder Dateiinhalte aus.

Rückgabe: 0 gültig (auch mit Warnungen), 1 technischer Fehler (Datei fehlt oder
ohne Leserecht), 2 ungültige Konfiguration, ungültige Daten oder ungültiger Aufruf.
"""
import argparse
from pathlib import Path
import sys

import yaml

from .auth import AUTH_DISABLED, password_limits
from .bootstrap import inspect_config, reader_auth_state
from .config import load_config

ROOT = Path(__file__).resolve().parent.parent


def reason(error):
    """Fehlerbeschreibung ohne Eingabewerte; Pydantic und YAML zitieren sonst Inhalte."""
    if isinstance(error, FileNotFoundError):
        return 'fehlt'
    if isinstance(error, PermissionError):
        return 'ohne Leserecht'
    if isinstance(error, OSError):
        return f'nicht lesbar ({error.strerror or type(error).__name__})'
    if isinstance(error, yaml.YAMLError):
        mark = getattr(error, 'problem_mark', None)
        return 'kein gültiges YAML' + (f' (Zeile {mark.line + 1})' if mark else '')
    if hasattr(error, 'errors'):  # pydantic.ValidationError
        found = error.errors(include_input=False, include_url=False)
        details = '; '.join(f"{'.'.join(map(str, item['loc'])) or 'Datei'}: {item['msg']}" for item in found[:5])
        return details + (f' (und {len(found) - 5} weitere)' if len(found) > 5 else '')
    return str(error)


def failure(error, fallback):
    path = (getattr(error, '__notes__', None) or [fallback])[-1]
    return f'{path}: {reason(error)}'


def report(path):
    """(Ausgabezeilen, Rückgabecode)."""
    lines = [f'Konfiguration:       {path}']
    try:
        config = load_config(path)
    except OSError as error:
        hint = ' Vollständig: sudo livescore --check' if isinstance(error, PermissionError) else ''
        return lines + ['', f'Fehler: {failure(error, path)}.{hint}'], 1
    except (ValueError, yaml.YAMLError) as error:
        return lines + ['', f'Ungültig: {failure(error, path)}'], 2
    lines += [f'Veranstaltungsdaten: {config.data_dir}', f'Zugangsdaten:        {config.auth.file}',
              f'Anmeldung:           {reader_auth_state(config)}']
    warnings, code, problem = [], 0, None
    if not config.auth.enabled:
        warnings.append(AUTH_DISABLED)
    limits = password_limits(config.auth.password_min_length, config.auth.password_max_length, path.name)
    if limits[2]:
        warnings.append(limits[2])
    try:
        inspect_config(path)
    except OSError as error:
        code, problem = 1, f'Fehler: {failure(error, config.data_dir)}'
    except (ValueError, yaml.YAMLError) as error:
        code, problem = 2, f'Ungültig: {failure(error, config.data_dir)}'
    lines.append('')
    lines += [f'Warnung: {warning}' for warning in warnings]
    lines.append(problem or 'Ergebnis: gültig')
    return lines, code


def main(arguments=None):
    parser = argparse.ArgumentParser(prog='livescore --check',
                                     description='Konfiguration und Veranstaltungsdaten lesend prüfen.')
    parser.add_argument('--config', type=Path, default=ROOT / 'config/livescore.yml', help=argparse.SUPPRESS)
    parser.add_argument('file', nargs='?', type=Path, metavar='DATEI', help='livescore.yml (Vorgabe: die installierte)')
    args = parser.parse_args(sys.argv[1:] if arguments is None else arguments)
    lines, code = report(args.file or args.config)
    print('\n'.join(lines))
    return code


if __name__ == '__main__':
    raise SystemExit(main())
