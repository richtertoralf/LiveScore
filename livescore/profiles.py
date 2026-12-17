"""Profilbibliothek und Anzeigevokabular; keine Wettkampfregeln."""
from pydantic import Field, ValidationError, model_validator

from .models import Choice, Count, CounterDefinition, FieldDefinition, ID, Model, ProfileRole, SportProfile


LANGUAGES = ("de", "en", "cs")
# Fallback for existing monolingual files only. Explicit translations always win.
PERIOD_TERMS = {
    "halbzeit": ("Halbzeit", "Half", "Poločas"),
    "runde": ("Runde", "Round", "Kolo"),
    "satz": ("Satz", "Set", "Set"),
    "abschnitt": ("Abschnitt", "Period", "Část"),
}
for aliases, key in ((('half', 'poločas'), 'halbzeit'), (('round', 'kolo'), 'runde'),
                     (('set',), 'satz'), (('period', 'část'), 'abschnitt')):
    for alias in aliases:
        PERIOD_TERMS[alias] = PERIOD_TERMS[key]
BREAK_TERMS = {
    "Halbzeit": ("Halbzeitpause", "Half-time", "Poločasová přestávka"),
    "Runde": ("Rundenpause", "Round break", "Přestávka mezi koly"),
    "Satz": ("Satzpause", "Set break", "Přestávka mezi sety"),
}
GENERIC_BREAK = ("Pause zwischen Abschnitten", "Break between periods", "Přestávka mezi částmi")
COUNTER_TERMS = {
    "fouls": ("Fouls", "Fouls", "Fauly"),
    # Blindenfußball, Belege in #28: en nach IBSA Blind Football Laws 2025–2029, Law 14; cs nach der tschechischen
    # Regelübersetzung (IBSA Futsal, Pravidla hry, Pravidlo 14). Eine amtliche deutsche Fassung gibt es nicht.
    "nächstes foul → double penalty": ("Nächstes Foul → Double Penalty", "Next foul → Double Penalty", "Další faul → druhý pokutový kop"),
    "double penalty": ("Double Penalty", "Double Penalty", "Druhý pokutový kop"),
    "teamfouls": ("Teamfouls", "Accumulated fouls", "Akumulované fauly"),
    "warnschwelle erreicht": ("Warnschwelle erreicht", "Warning threshold reached", "Dosažena varovná hranice"),
    "kritische schwelle erreicht": ("Kritische Schwelle erreicht", "Critical threshold reached", "Dosažena kritická hranice"),
}


def translated(value, terms, index):
    return terms.get(value.casefold(), (value, value, value))[index]


def display_profile(profile):
    """All three languages together, without changing the stored event snapshot."""
    if profile is None:
        return None
    result = profile.model_dump(mode="json")
    base_period = PERIOD_TERMS.get(profile.period_label.casefold())
    for index, language in enumerate(LANGUAGES):
        labels = result['translations'].setdefault(language, {})
        defaults = dict(name=profile.sport, period_label=translated(profile.period_label, PERIOD_TERMS, index),
                        break_label=BREAK_TERMS.get(base_period[0] if base_period else '', GENERIC_BREAK)[index], hint='',
                        score_label='', sets_label=('Gewonnene Sätze','Sets won','Vyhrané sety')[index])
        for key, default in defaults.items():
            labels[key] = labels.get(key) or default
    for counter in result['counters']:
        for index, language in enumerate(LANGUAGES):
            labels = counter['translations'].setdefault(language, {})
            for key, fallback in (('label', counter['label']),
                                  ('warning_label', counter['warning_label'] or 'Warnschwelle erreicht'),
                                  ('critical_label', counter['critical_label'] or 'Kritische Schwelle erreicht')):
                labels[key] = labels.get(key) or translated(fallback, COUNTER_TERMS, index)
    return result


def structure(profile):
    """Fields which give meaning to period numbers and recorded counter histories."""
    profile = profile or SportProfile()
    return (profile.periods, {c.id: c.reset_each_period for c in profile.counters},
            profile.score_mode, profile.sets_enabled)


class ProfileEntry(Model):
    id: ID
    profile: SportProfile


class ProfileLibrary(Model):
    schema_version: int = Field(default=1, strict=True, ge=1, le=1)
    revision: Count = 0
    profiles: list[ProfileEntry] = Field(default_factory=list)
    bundled_profiles: list[ID] = Field(default_factory=list)

    @model_validator(mode="after")
    def unique(self):
        if len({entry.id for entry in self.profiles}) != len(self.profiles):
            raise ValueError('Profil-IDs müssen eindeutig sein.')
        return self

    def view(self):
        return dict(revision=self.revision, profiles=[dict(id=p.id, profile=display_profile(p.profile)) for p in self.profiles])


def save_library(path, library):
    from .storage import atomic_write
    checked = ProfileLibrary.model_validate(library.model_dump())
    atomic_write(path, checked.model_dump_json(indent=2) + '\n', preserve_owner=True)


def standard_profiles():
    """Shipped starting configurations; nothing here selects sports-specific logic."""
    def profile(identifier, names, periods, period, pause, mode='total', steps=(1,), sets=False,
                score=('Tore', 'Goals', 'Góly'), hint=('', '', '')):
        return ProfileEntry(id='standard-' + identifier, profile=SportProfile(
            sport=identifier, periods=periods, period_label=period[0], score_mode=mode,
            score_steps=list(steps), sets_enabled=sets,
            translations={lang: dict(name=names[i], period_label=period[i], break_label=pause[i],
                score_label=score[i], sets_label=('Gewonnene Sätze','Sets won','Vyhrané sety')[i], hint=hint[i])
                for i, lang in enumerate(LANGUAGES)}))
    half = ('Halbzeit', 'Half', 'Poločas')
    half_break = ('Halbzeitpause', 'Half-time', 'Poločasová přestávka')
    set_name = ('Satz', 'Set', 'Set')
    set_break = ('Satzpause', 'Set break', 'Přestávka mezi sety')
    # Bezeichnungen nach den Regelwerken, Belege in #28; sie gelten nur für neu bereitgestellte Standardprofile.
    # Die Regelwerke zählen Punkte; „Satzpunkt“ wäre der Satzball (FIVB Regel 6, ITTF Laws 2.11, IBSA Showdown).
    points = ('Punkte', 'Points', 'Body v setu')
    blind = profile('blind-football', ('Blindenfußball','Blind football','Fotbal pro nevidomé'), 2, half, half_break)
    blind.profile.counters = [CounterDefinition(id='team_fouls',label='Teamfouls', warning_at=4,critical_at=5,
        translations={lang: dict(label=('Teamfouls','Accumulated fouls','Akumulované fauly')[i],
            warning_label=('4 Teamfouls erreicht','4 accumulated fouls recorded','Zaznamenány 4 akumulované fauly')[i],
            critical_label=('Ab 5 Teamfouls','5 or more accumulated fouls','5 a více akumulovaných faulů')[i])
            for i,lang in enumerate(LANGUAGES)})]
    showdown = profile('showdown', ('Showdown','Showdown','Showdown'), 3, set_name, set_break,
        mode='period', steps=(1,2), sets=True, score=points,
        hint=('Best-of-Three als Ausgangspunkt; andere Formate vor Spielbeginn einstellen.',
              'Best of three by default; configure other formats before play.',
              'Výchozí formát na dva vítězné sety; jiný formát nastavte před zápasem.'))
    # Pause: en nach World Boxing 1.1.7 („rest period“), cs nach ČBA Soutěžní řád boxu 2025, čl. 27.
    boxing = profile('boxing', ('Boxen','Boxing','Box'), 3,
        ('Runde','Round','Kolo'),('Rundenpause','Rest period','Minutová pauza mezi koly'), mode='none', score=('', '', ''))
    boxing.profile.roles = {
        'participant_1':ProfileRole(id='red',labels=dict(zip(LANGUAGES,('Rote Ecke','Red corner','Červený roh')))),
        'participant_2':ProfileRole(id='blue',labels=dict(zip(LANGUAGES,('Blaue Ecke','Blue corner','Modrý roh'))))}
    boxing.profile.show_details = boxing.profile.show_officials = False
    boxing.profile.match_term = 'bout'  # Oberflächen sagen „Kampf“ statt „Spiel“
    boxing.profile.fields = boxing_fields()
    # de nach DBV-WKB, en nach World Boxing; cs: Kürzel des Kampfprotokolls nach ČBA čl. 16.
    boxing.profile.result_methods = [choice(*item) for item in (
        ('points', 'Sieg nach Punkten (WP)', 'Win on points', 'WP'),
        ('rsc', 'Sieg durch Abbruch (RSC)', 'Referee stops contest', 'RSC'),
        ('rsc_i', 'Sieg durch Verletzung (RSC-I)', 'Referee Stops Contest – Injury (RSC-I)', 'RSC-I'),
        ('ko', 'Sieg durch Niederschlag (KO)', 'Knockout', 'KO'),
        ('abandon', 'Sieg durch Aufgabe (ABD)', 'Abandonment', 'ABD'),
        ('disqualification', 'Sieg durch Disqualifikation (DSQ)', 'Disqualification', 'DSQ'),
        ('walkover', 'Sieg durch Walkover (WO)', 'Walkover', 'WO'),
        ('draw', 'Unentschieden (DRAW)', 'Draw', 'N (remíza)'))]
    # de nach WKB §§ 97 und 99, en nach WB 6.1.1, cs nach ČBA čl. 15.
    boxing.profile.official_roles = [choice('referee', 'Ringrichter', 'Referee', 'ringový rozhodčí'),
                                     choice('judge', 'Punktrichter', 'Judge', 'bodový rozhodčí')]
    football = profile('football', ('Fußball','Football','Fotbal'), 2, half, half_break)
    handball = profile('handball', ('Handball','Handball','Házená'), 2, half, half_break)
    table = profile('table-tennis', ('Tischtennis','Table tennis','Stolní tenis'), 5,
        ('Satz','Game','Set'),('Satzpause','Game interval','Přestávka mezi sety'), mode='period', sets=True,
        score=points, hint=(
            'Best-of-Five als Ausgangspunkt; andere Formate vor Spielbeginn einstellen.',
            'Best of five by default; configure other formats before play.',
            'Výchozí formát na tři vítězné sety; jiný formát nastavte před zápasem.'))
    table.profile.translations['en'].sets_label = 'Games won'
    # Offizielle des Spiels: de nach DTTB-Regeln A 5.11/5.12, en nach ITTF Laws 2.5.11/2.5.12, cs nach ČAST,
    # Pravidla 2.5.11/2.5.12. Die ID referee ist die Funktion ohne Zuordnung; der Oberschiedsrichter
    # (ITTF Regulations 3.3.1) leitet den Wettbewerb, nicht das einzelne Spiel.
    table.profile.official_roles = [choice('referee', 'Schiedsrichter', 'Umpire', 'rozhodčí'),
                                    choice('assistant_umpire', 'Schiedsrichter-Assistent', 'Assistant umpire', 'asistent rozhodčího')]
    # Pause zwischen den Sätzen: en nach FIVB Regel 18.1 („interval“).
    volleyball = profile('volleyball', ('Volleyball','Volleyball','Volejbal'), 5, set_name, ('Satzpause', 'Interval', 'Přestávka mezi sety'),
        mode='period', sets=True, score=points)
    return [blind, showdown, boxing, football, handball, table, volleyball]


def choice(identifier, *labels):
    return Choice(id=identifier, labels=dict(zip(LANGUAGES, labels)))


def boxing_fields():
    """Startfelder des Boxprofils; alle Texte und die Sichtbarkeit sind im Profil änderbar."""
    def field(identifier, target, kind, labels, public=True, unit='', source=None, options=()):
        return FieldDefinition(id=identifier, target=target, type=kind, unit=unit, public=public, source=source,
                               options=[choice(*option) for option in options],
                               translations={lang: dict(label=labels[i]) for i, lang in enumerate(LANGUAGES)})
    return [
        field('first_name', 'participant', 'text', ('Vorname', 'First name', 'Jméno')),
        field('last_name', 'participant', 'text', ('Nachname', 'Last name', 'Příjmení')),
        field('nation_code', 'participant', 'text', ('Nationenkürzel', 'Nation code', 'Kód země')),
        field('birth_date', 'participant', 'date', ('Geburtsdatum', 'Date of birth', 'Datum narození'), public=False),
        field('birth_year', 'participant', 'number', ('Geburtsjahr', 'Year of birth', 'Rok narození'), public=False),
        field('age', 'participant', 'age', ('Alter', 'Age', 'Věk'), public=False, source='birth_date'),
        field('height', 'participant', 'number', ('Größe', 'Height', 'Výška'), unit='cm'),
        field('reach', 'participant', 'number', ('Reichweite', 'Reach', 'Dosah'), unit='cm'),
        field('record', 'participant', 'text', ('Bilanz', 'Record', 'Bilance')),
        field('total_bouts', 'participant', 'number', ('Bisherige Kämpfe', 'Previous bouts', 'Předchozí zápasy')),
        field('wins', 'participant', 'number', ('Siege', 'Wins', 'Výhry')),
        field('losses', 'participant', 'number', ('Niederlagen', 'Losses', 'Prohry')),
        field('draws', 'participant', 'number', ('Unentschieden', 'Draws', 'Remízy')),
        field('stance', 'participant', 'choice', ('Auslage', 'Stance', 'Postoj'), options=(
            ('orthodox', 'Rechtsauslage', 'Orthodox', 'Pravák'),
            ('southpaw', 'Linksauslage', 'Southpaw', 'Levák'))),
        field('weight_category', 'match', 'text', ('Gewichtsklasse', 'Weight category', 'Váhová kategorie')),
        field('weight_limit', 'match', 'number', ('Gewichtsgrenze', 'Weight limit', 'Váhový limit'), unit='kg'),
        field('weight_limit_type', 'match', 'choice', ('Art der Grenze', 'Limit type', 'Typ limitu'), options=(
            ('max', 'bis', 'up to', 'do'),
            ('min', 'über', 'over', 'nad'))),
        field('age_class', 'match', 'text', ('Altersklasse', 'Age category', 'Věková kategorie')),
        field('gender_category', 'match', 'text', ('Geschlechtsklasse', 'Gender category', 'Kategorie podle pohlaví')),
        field('rounds', 'match', 'number', ('Rundenzahl', 'Number of rounds', 'Počet kol')),
        field('round_duration', 'match', 'number', ('Rundendauer', 'Round duration', 'Délka kola'), unit='s'),
        field('rest_duration', 'match', 'number', ('Dauer der Rundenpause', 'Rest period', 'Pauza mezi koly'), unit='s'),
        field('weigh_in', 'match_participant', 'number', ('Wiegegewicht', 'Official weight', 'Hmotnost při vážení'), unit='kg'),
        field('planned_weight', 'match_participant', 'number', ('Gemeldetes Gewicht', 'Declared weight', 'Nahlášená hmotnost'), unit='kg'),
        field('time_status', 'match', 'text', ('Zeitstatus', 'Time status', 'Stav času'), public=False),
    ]


# Listen eines Standardprofils, deren neue Einträge eine spätere Version einmal ergänzt, mit Markerpräfix.
# Felder tragen kein Präfix: So schrieb es die erste Version dieser Ergänzung.
UPGRADED = (('fields', ''), ('result_methods', 'result_methods--'), ('official_roles', 'official_roles--'))
# Einzelwerte eines Standardprofils, die eine spätere Version einmal setzt, solange der Vorgabewert gilt.
UPGRADED_VALUES = ('match_term',)


def position(items, standard, index):
    """Platz für standard[index]: hinter dem letzten vorhandenen Vorgänger, sonst vor dem ersten Nachfolger."""
    ids = [item.id for item in items]
    before = [ids.index(item.id) + 1 for item in standard[:index] if item.id in ids]
    after = [ids.index(item.id) for item in standard[index + 1:] if item.id in ids]
    return max(before) if before else min(after) if after else len(ids)


def provision_profiles(path, added=None):
    """Atomically add uninstalled defaults, preserving IDs, edits and deliberate deletions.

    Ein schon installiertes Standardprofil erhält neue Standardfelder, Ergebnisarten und Funktionen, je Eintrag
    genau einmal und an seiner Standardposition. Vorhandene Einträge und Texte bleiben, wie sie sind; ein danach
    bewusst entfernter Eintrag bleibt entfernt. Bereitgestellte Einträge stehen als „Profil-ID--Feld-ID“ bzw.
    „Profil-ID--result_methods--ID“ und „Profil-ID--official_roles--ID“ in bundled_profiles; ältere Versionen
    lesen diese Einträge unverändert mit. Passt ein Eintrag nicht zu einem angepassten Profil, etwa ein
    berechnetes Feld ohne seine Quelle, bleibt er weg. Einzelwerte wie match_term setzt das Upgrade genau einmal
    („Profil-ID--match_term“), und nur, solange das Profil noch den Vorgabewert trägt. Ergänzte Einträge kommen als (Profil-ID, Liste, ID)
    in die Liste added, falls angegeben."""
    if path.is_symlink():
        raise ValueError('Profilbibliothek darf kein symbolischer Link sein.')
    library = ProfileLibrary.model_validate_json(path.read_text(encoding='utf-8')) if path.exists() else ProfileLibrary()
    known = {p.id for p in library.profiles}
    installed = set(library.bundled_profiles)
    changed = False
    for entry in standard_profiles():
        if entry.id not in installed:
            if entry.id not in known:
                library.profiles.append(entry)
            library.bundled_profiles.append(entry.id)
            changed = True
        current = next((p for p in library.profiles if p.id == entry.id), None)
        for key, prefix in UPGRADED:
            standard = getattr(entry.profile, key)
            for index, item in enumerate(standard):
                marker = f'{entry.id}--{prefix}{item.id}'
                if marker in installed:
                    continue
                items = getattr(current.profile, key) if current else []
                if current and all(i.id != item.id for i in items):
                    place = position(items, standard, index)
                    items.insert(place, item.model_copy(deep=True))
                    try:
                        SportProfile.model_validate(current.profile.model_dump())
                    except ValidationError:
                        items.pop(place)
                        continue
                    if added is not None:
                        added.append((entry.id, key, item.id))
                library.bundled_profiles.append(marker)
                changed = True
        for key in UPGRADED_VALUES:
            marker = f'{entry.id}--{key}'
            if marker in installed:
                continue
            if current and getattr(current.profile, key) == SportProfile.model_fields[key].default:
                setattr(current.profile, key, getattr(entry.profile, key))
            library.bundled_profiles.append(marker)
            changed = True
    if changed:
        library.revision += 1
        save_library(path, library)
    return library
