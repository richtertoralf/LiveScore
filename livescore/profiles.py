"""Profilbibliothek und Anzeigevokabular; keine Wettkampfregeln."""
from pydantic import Field, model_validator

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
    "nächstes foul → double penalty": ("Nächstes Foul → Double Penalty", "Next foul → Double Penalty", "Další faul → Double Penalty"),
    "double penalty": ("Double Penalty", "Double Penalty", "Double Penalty"),
    "teamfouls": ("Teamfouls", "Team fouls", "Týmové fauly"),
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
    points = ('Satzpunkte', 'Set points', 'Body v setu')
    blind = profile('blind-football', ('Blindenfußball','Blind football','Fotbal nevidomých'), 2, half, half_break)
    blind.profile.counters = [CounterDefinition(id='team_fouls',label='Teamfouls', warning_at=4,critical_at=5,
        translations={lang: dict(label=('Teamfouls','Team fouls','Týmové fauly')[i],
            warning_label=('4 Teamfouls erreicht','4 team fouls recorded','Zaznamenány 4 týmové fauly')[i],
            critical_label=('Ab 5 Teamfouls','5 or more team fouls','5 a více týmových faulů')[i])
            for i,lang in enumerate(LANGUAGES)})]
    showdown = profile('showdown', ('Showdown','Showdown','Showdown'), 3, set_name, set_break,
        mode='period', steps=(1,2), sets=True, score=points,
        hint=('Best-of-Three als Ausgangspunkt; andere Formate vor Spielbeginn einstellen.',
              'Best of three by default; configure other formats before play.',
              'Výchozí formát na dva vítězné sety; jiný formát nastavte před zápasem.'))
    boxing = profile('boxing', ('Boxen','Boxing','Box'), 3,
        ('Runde','Round','Kolo'),('Rundenpause','Round break','Přestávka mezi koly'), mode='none', score=('', '', ''))
    boxing.profile.roles = {
        'participant_1':ProfileRole(id='red',labels=dict(zip(LANGUAGES,('Rote Ecke','Red corner','Červený roh')))),
        'participant_2':ProfileRole(id='blue',labels=dict(zip(LANGUAGES,('Blaue Ecke','Blue corner','Modrý roh'))))}
    boxing.profile.show_details = boxing.profile.show_officials = False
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
        score=('Satzpunkte','Game points','Body v setu'), hint=(
            'Best-of-Five als Ausgangspunkt; andere Formate vor Spielbeginn einstellen.',
            'Best of five by default; configure other formats before play.',
            'Výchozí formát na tři vítězné sety; jiný formát nastavte před zápasem.'))
    table.profile.translations['en'].sets_label = 'Games won'
    volleyball = profile('volleyball', ('Volleyball','Volleyball','Volejbal'), 5, set_name, set_break,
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


def provision_profiles(path, added=None):
    """Atomically add uninstalled defaults, preserving IDs, edits and deliberate deletions.

    Ein schon installiertes Standardprofil erhält neue Standardfelder, je Feld genau einmal und hinter seinem
    Standard-Vorgänger; vorhandene Felder bleiben, wie sie sind, und ein danach bewusst entferntes Feld bleibt entfernt. Bereitgestellte Felder stehen
    als „Profil-ID--Feld-ID“ in bundled_profiles; ältere Versionen lesen diese Einträge unverändert mit.
    Ergänzte Felder kommen als „Profil-ID: Feld-ID“ in die Liste added, falls angegeben."""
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
        for index, field in enumerate(entry.profile.fields):
            marker = f'{entry.id}--{field.id}'
            if marker in installed:
                continue
            ids = [f.id for f in current.profile.fields] if current else []
            if current and field.id not in ids:
                before = [ids.index(f.id) + 1 for f in entry.profile.fields[:index] if f.id in ids]
                current.profile.fields.insert(max(before, default=len(ids)), field.model_copy(deep=True))
                if added is not None:
                    added.append(f'{entry.id}: {field.id}')
            library.bundled_profiles.append(marker)
            changed = True
    if changed:
        library.revision += 1
        save_library(path, library)
    return library
