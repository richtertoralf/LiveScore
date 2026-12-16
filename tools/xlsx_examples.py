"""Beispiel-Arbeitsmappen unter examples/xlsx/ erzeugen (#65).

Nur synthetische oder bereits veröffentlichte Beispieldaten; die Referees des
Prag-Beispiels werden durch synthetische ersetzt. Aufruf aus dem Repository:

    .venv/bin/python -m tools.xlsx_examples
"""
from datetime import date, time
from pathlib import Path

from livescore import xlsx_import
from livescore.models import Event, Match, Participant, PlayArea, Referee, State
from livescore.profiles import standard_profiles
from livescore.storage import load

ROOT = Path(__file__).resolve().parents[1]
TARGET = ROOT / 'examples/xlsx'


def boxing():
    return load(ROOT / 'examples/boxen-beispiel-2026.json')


def blind_football():
    """Prag-Beispiel mit synthetischen Referees; Mannschaften und Spielplan bleiben."""
    state = load(ROOT / 'examples/prague-2026.json')
    names = {referee.id: chr(ord('a') + index) for index, referee in enumerate(state.referees)}
    state.referees = [Referee(id=f'referee-{names[r.id]}', name=f'Referee {names[r.id].upper()}') for r in state.referees]
    for match in state.matches:
        match.officials = [f'referee-{names[r]}' for r in match.officials]
        match.official_roles = {f'referee-{names[r]}': role for r, role in match.official_roles.items()}
    return State.model_validate(state.model_dump())


def showdown():
    """Synthetisches Showdown-Turnier mit dem Standardprofil."""
    profile = next(entry.profile for entry in standard_profiles() if entry.id == 'standard-showdown')
    people = [('anna-probe', 'Anna Probe', 'DE', 'SV Musterstadt'), ('bert-beispiel', 'Bert Beispiel', 'CZ', 'TJ Vzor'),
              ('clara-muster', 'Clara Muster', 'AT', 'SC Beispieldorf'), ('dan-test', 'Dan Test', 'DE', 'SV Musterstadt')]
    games = [('game-01', 1, time(10, 0), 'table-1', 'anna-probe', 'bert-beispiel', ['referee-a']),
             ('game-02', 2, time(10, 0), 'table-2', 'clara-muster', 'dan-test', ['referee-b']),
             ('game-03', 3, time(11, 0), 'table-1', 'anna-probe', 'clara-muster', ['referee-b']),
             ('game-04', 4, time(11, 0), 'table-2', 'bert-beispiel', 'dan-test', ['referee-a'])]
    day = date(2027, 3, 13)
    return State(
        event=Event(name='Showdown-Beispielturnier 2027', date_from=day, date_to=day, location='Musterhalle, Musterstadt',
                    organizer='SV Musterstadt', timezone='Europe/Berlin', sport_profile=profile),
        play_areas=[PlayArea(id='table-1', label='Table 1'), PlayArea(id='table-2', label='Table 2')],
        participants=[Participant(id=i, name=n, short_name=n.split()[1].upper(), country_code=c, club=club)
                      for i, n, c, club in people],
        referees=[Referee(id='referee-a', name='Referee A'), Referee(id='referee-b', name='Referee B')],
        matches=[*(Match(id=i, order=o, date=day, time=t, play_area_id=a, stage='Gruppenphase', round='Gruppe A',
                         participant_1=p1, participant_2=p2, officials=officials)
                   for i, o, t, a, p1, p2, officials in games),
                 Match(id='game-05', order=5, date=day, time=time(13, 0), play_area_id='table-1', stage='Finale',
                       round='Finale', placeholder_1='Erster Gruppe A', placeholder_2='Zweiter Gruppe A')])


# Dateiname, Erzeugung und Sprache der Arbeitsmappe.
EXAMPLES = (('boxen-beispiel.xlsx', boxing, 'de'),
            ('blindenfussball-beispiel.xlsx', blind_football, 'cs'),
            ('showdown-beispiel.xlsx', showdown, 'en'))


def main():
    TARGET.mkdir(exist_ok=True)
    for name, build, language in EXAMPLES:
        (TARGET / name).write_bytes(xlsx_import.workbook(build(), language))
        print(TARGET / name)


if __name__ == '__main__':
    main()
