import { t, roleText, errorText, profileText, useTerms } from './i18n.js';
import { $, escape as e, Connection, uuid, matchDateTime, matchOrder, message } from './common.js';
import { csrfHeaders, isAdmin } from './auth-client.js';
import { renderProfiles } from './profiles.js';
// Titel und Texte erst beim Aufbau übersetzen: Die Wortwahl des Sportprofils (match_term) steht dann fest.
const steps = () => ({
  event: {step:3, purpose:t('Name, Datum, Ort und Logos für Bedienung, Live-Ausgabe und öffentlichen Spielplan.'), title:t('Veranstaltung'), fields:[['name',t('Name')],['date_from',t('Datum von'),'date'],['date_to',t('Datum bis'),'date'],['start_time',t('Veranstaltungsbeginn'),'optional-time'],['location',t('Ort'),'optional'],['sport',t('Sportart'),'optional'],['organizer',t('Veranstalter'),'optional'],['logo_path',t('Logo-Pfad'),'optional'],['organizer_logo_path',t('Logo-Pfad des Veranstalters'),'optional'],['score_label',t('Score-Bezeichnung')],['timezone',t('Zeitzone (optional, z. B. Europe/Berlin)'),'optional'],['schedule_published',t('Spielplan öffentlich freigeben'),'checkbox']]},
  'play-areas': {step:4, purpose:t('Wettkampfflächen wie Ring, Feld oder Tisch. Jedes Spiel braucht eine.'), title:t('Play Areas'), key:'play_areas', fields:[['label',t('Bezeichnung (z. B. Field 1)')]]},
  referees: {step:5, purpose:t('Officials, die Spielen zugeordnet werden können (optional).'), title:t('Referees'), key:'referees', fields:[['name',t('Name')],['country_code',t('Ländercode (optional, z. B. DE)'),'optional']]},
  participants: {step:6, wide:true, purpose:t('Mannschaften oder Einzelpersonen mit den Zusatzfeldern des Sportprofils.'), title:t('Teilnehmer'), key:'participants', target:'participant', fields:[['name',t('Name')],['short_name',t('Kurzname'),'optional'],['country_code',t('Ländercode (optional, z. B. DE)'),'optional'],['club',t('Verein (optional)'),'optional'],['logo_path',t('Logo-Pfad'),'optional']]},
  matches: {step:7, wide:true, purpose:t('Ansetzungen mit Reihenfolge, Zeit, Play Area und Paarung. Offene Paarungen sind erlaubt.'), title:t('Spielplan'), key:'matches', target:'match', fields:[['order',t('Kampf- bzw. Spielnummer (optional)'),'number'],['date',t('Datum'),'date'],['time',t('Uhrzeit'),'time'],['play_area_id',t('Play Area'),'areas'],['stage',t('Turnierphase (optional, z. B. Gruppenphase)'),'optional'],['stage_label',t('Turnierphase englisch (optional)'),'optional'],['round',t('Runde / Bezeichnung'),'optional'],['round_label',t('Runde englisch (optional)'),'optional'],['participant_1',t('Teilnehmer 1'),'people'],['participant_2',t('Teilnehmer 2'),'people'],['placeholder_1',t('Platzhalter 1'),'optional'],['placeholder_2',t('Platzhalter 2'),'optional']]}
});
let definitions = steps();
let initialized = false, selectionToken = null, fieldSignature = null, csvUpload = null;
let requestedMatch = new URLSearchParams(location.search).get('match');
let removal = null;
// Einrichtung in Schritten (UI-Standard: Kachel mit Zweck und Zustandszeile; Anzeige oben, Steuerung unten).
// Listen zeigen zuerst die Einträge; das Formular erscheint erst mit „Neuer Eintrag“ oder einem Eintrag.
const savedAt = {};
function states(id, lines) {
  // Zustand als Wort mit Punkt: normal (erledigt), Warnung mit Handlung oder Hinweis; nie Rot für einen fehlenden Schritt.
  $(id).innerHTML = lines.filter(Boolean).map(([level, text]) => `<p class="state state--${level}">${e(text)}</p>`).join('');
}
// Zahlwort ohne Pluralregeln je Sprache: Einzahl und Mehrzahl sind eigene Texte.
const count = (n, one, many) => (n === 1 ? one : many).replace('{n}', n);
function openSection() {
  const target = location.hash.length > 1 && document.getElementById(decodeURIComponent(location.hash.slice(1)));
  if (!target) return;
  for (let details = target.closest('details') || target.querySelector(':scope > details'); details; details = details.parentElement?.closest('details')) details.open = true;
  target.scrollIntoView();
}
addEventListener('hashchange', openSection);
// Ein Klick auf den schon gewählten Bereich ändert die Adresse nicht und löst kein hashchange aus.
document.querySelector('.section-nav')?.addEventListener('click', event => { if (event.target.closest('a')) requestAnimationFrame(openSection); });
let matchParticipantFields = new Map();
const boutCounts = ['total_bouts', 'wins', 'losses', 'draws'];
const boutTotalWarning = 'Kampfanzahl stimmt nicht mit der Summe aus Siegen, Niederlagen und Unentschieden überein.';
const app = new Connection(render);
function selectOptions(kind, state) {
  return '<option value="">'+(kind === 'people' ? t('Noch offen') : t('Bitte wählen'))+'</option>' + (kind === 'people' ? state.participants : state.play_areas).map(i => `<option value="${e(i.id)}">${e(i.name || i.label)}</option>`).join('');
}
// Profilfelder der Veranstaltung; Altersfelder werden berechnet und nicht erfasst.
const profileFields = (state, target) => (state.event?.sport_profile?.fields || []).filter(f => f.target === target && f.type !== 'age');
function fieldLabel(field) {
  return roleText({labels:{de:field.translations.de.label,en:field.translations.en.label,cs:field.translations.cs.label}}) + (field.unit ? ` (${field.unit})` : '') + (field.public ? '' : ` · ${t('nicht öffentlich')}`);
}
function fieldInput(field, name, value) {
  const id = `field-${name.replaceAll(':','-')}`;
  const count = field.target === 'participant' && field.type === 'number' && boutCounts.includes(field.id);
  const constraints = count ? 'min="0" step="1"' : field.type === 'number' ? 'step="any"' : 'maxlength="200"';
  const input = field.type === 'choice'
    ? `<select id="${id}" name="${e(name)}"><option value="">—</option>${field.options.map(o => `<option value="${e(o.id)}" ${o.id === value ? 'selected' : ''}>${e(roleText(o))}</option>`).join('')}</select>`
    : `<input id="${id}" name="${e(name)}" type="${{number:'number',date:'date'}[field.type] || 'text'}" ${constraints} value="${e(value ?? '')}">`;
  return `<div><label for="${id}">${e(fieldLabel(field))}</label>${input}</div>`;
}
function readFields(form, prefix, state, target) {
  const values = {};
  for (const field of profileFields(state, target)) {
    const value = form.elements.namedItem(prefix + field.id)?.value ?? '';
    if (value !== '') values[field.id] = field.type === 'number' ? Number(value) : value;
  }
  return values;
}
function slotLabel(state, slot) {
  return roleText(state.event?.sport_profile?.roles?.[`participant_${slot}`])
    || t(slot === 1 ? 'Teilnehmer 1' : 'Teilnehmer 2');
}
function showMatchParticipantFields(form, state) {
  $('#participant-fields').innerHTML = [1,2].flatMap(slot => {
    const pid = form.elements.namedItem(`participant_${slot}`).value;
    if (!pid) return [];
    return profileFields(state, 'match_participant').map(field => {
      const input = fieldInput(field, `participant_field:${slot}:${field.id}`, matchParticipantFields.get(pid)?.[field.id]);
      return input.replace('</label>', ` · ${e(slotLabel(state, slot))}</label>`);
    });
  }).join('');
}
function matchListLabel(state, match) {
  const names = [1,2].map(slot => state.participants.find(p => p.id === match[`participant_${slot}`])?.name
    || match[`placeholder_${slot}`]);
  return `${matchDateTime(match)} · ${names.join(' – ')}`;
}
function render(state) {
  useTerms(state.event?.sport_profile);
  renderProfiles(app, state);
  // Die Arbeitsmappe erscheint in der gewählten Sprache; ein Sprachwechsel lädt die Seite neu.
  $('#xlsx-current').href = `/api/v1/xlsx?language=${document.documentElement.lang}`;
  $('#xlsx-blank').href = `/api/v1/xlsx?language=${document.documentElement.lang}&blank=true`;
  if (selectionToken !== state.selection_token) {
    if (document.querySelector('form[data-dirty]')) message(t('Veranstaltung wurde gewechselt. Ungespeicherte Formulare wurden geschlossen.'));
    initialized = false; selectionToken = state.selection_token; showCsv(null);
    for (const key of Object.keys(savedAt)) delete savedAt[key];
    $('#saved-import').textContent = '';
  }
  const profile = state.event?.sport_profile;
  const signature = JSON.stringify(profile ? [profile.fields, profile.official_roles, profile.roles, profile.match_term] : null);
  if (signature !== fieldSignature) {
    if (initialized && document.querySelector('form[data-dirty]')) message(t('Profilfelder wurden geändert. Ungespeicherte Formulare wurden geschlossen.'));
    initialized = false; fieldSignature = signature;
  }
  const ready = !!state.active_event_id;
  // Ohne Veranstaltung: Hinweis mit Handlung; der Admin erreicht die Profilbibliothek zugeklappt.
  $('#no-event').hidden = ready;
  for (const element of [$('.section-nav'), $('#csv-import'), $('#forms'), $('#step-ready')]) element.hidden = !ready;
  $('#step-profile').hidden = !ready && !isAdmin();
  if (!ready) {
    $('#forms').innerHTML = ''; $('#config-status').textContent = ''; showStates(state);
    return;
  }
  if (!initialized) {
    // Aufgeklappte Angaben und offene Formulare bleiben bei einem Neuaufbau so, wie der Bediener sie gelassen hat.
    const eventOpen = $('#event-edit')?.open ?? false;
    definitions = steps();
    $('#forms').innerHTML = Object.entries(definitions).map(([kind, def]) => section(kind, def, state)).join('');
    if (eventOpen) $('#event-edit').open = true;
    initialized = true;
    Object.keys(definitions).forEach(kind => fill(kind, kind === 'event' ? state.event : null, state));
    const form = $('form[data-kind="matches"]');
    form.id = 'match-editor';
    form.querySelector('.form-buttons').insertAdjacentHTML('beforeend',
      `<button type="button" data-action="remove-match" class="danger" hidden>${t('Spiel entfernen')}</button>`);
    const requested = state.matches.find(match => match.id === requestedMatch && match.status === 'scheduled');
    requestedMatch = null;
    if (requested) edit('matches', requested, state);
    else openSection();
  }
  showStates(state);
  const active = state.matches.find(m => m.id === state.active_match_id);
  const running = active && ['ready','live','paused'].includes(active.status);
  // Während eines Spiels bleiben nur dieses Spiel, seine Teilnehmer und Officials sowie Veranstaltung und Play Areas gesperrt.
  const locked = {participants:new Set(running ? [active.participant_1, active.participant_2] : []), referees:new Set(running ? active.officials : [])};
  $('#config-status').textContent = running ? t('Ein Spiel ist vorbereitet oder läuft: Veranstaltung, Play Areas sowie Teilnehmer und Officials dieses Spiels sind bis zum Spielende gesperrt.') : '';
  for (const [kind, def] of Object.entries(definitions)) {
    const form = $(`form[data-kind="${kind}"]`);
    const blocked = !!running && ['event','play-areas'].includes(kind);
    form.querySelector('fieldset').disabled = blocked;
    const effect = form.querySelector('.effect');
    effect.textContent = blocked ? t('Gesperrt, solange ein Spiel vorbereitet ist oder läuft.') : t('Wirkt sofort für alle Bediener und die Live-Ausgabe.');
    effect.classList.toggle('lock', blocked);
    if (!form.dataset.dirty) {
      if (kind === 'event') fill(kind, state.event, state);
      else fill(kind, state[def.key].find(item => item.id === form.elements.namedItem('id').value), state);
    }
    $(`#saved-${kind}`).textContent = savedAt[kind] ? `${t('Gespeichert')} ${savedAt[kind]}` : '';
    if (def.key) {
      const items = kind === 'matches' ? [...state.matches].sort(matchOrder) : state[def.key];
      const current = !form.hidden && form.elements.namedItem('id').value;
      $(`#count-${kind}`).textContent = `(${items.length})`;
      $(`#list-${kind}`).innerHTML = items.map(i => {
        const label = kind === 'matches' ? matchListLabel(state, i) : i.name || i.label;
        // Geplant ist der Normalfall der Liste; nur ein abweichender Zustand steht am Eintrag.
        const status = i.status && i.status !== 'scheduled' ? ' · ' + t({ready:'BEREIT',live:'LÄUFT',paused:'LÄUFT',finished:'BEENDET'}[i.status]) : '';
        const warning = kind === 'participants' && state.bout_record_warnings?.includes(i.id) ? ' · ' + t('Kampfstatistik prüfen') : '';
        const disabled = (kind === 'matches' && i.status !== 'scheduled') || locked[kind]?.has(i.id);
        return `<button type="button" data-edit="${kind}" data-id="${e(i.id)}" ${i.id === current ? 'aria-current="true"' : ''} ${disabled ? 'disabled' : ''}>${e(label + status + warning)}</button>`;
      }).join('');
    }
  }
}
// Zustandszeilen der Schritte: Was die Arbeitsmappe gefüllt hat, erscheint als erledigt; Fehlendes nennt die Handlung.
function showStates(state) {
  const profile = state.event?.sport_profile;
  if (!state.active_event_id) {
    states('#state-profile', [['hint', t('Ohne Veranstaltung ist nur die Profilbibliothek bearbeitbar.')]]);
    return;
  }
  const fields = profile?.fields?.length || 0;
  states('#state-profile', [profile
    ? ['normal', [profileText(profile, 'name') || profile.sport, fields && count(fields, t('1 Zusatzfeld'), t('{n} Zusatzfelder'))].filter(Boolean).join(' · ')]
    : ['hint', t('Ohne Sportprofil: ein Score je Teilnehmer, keine Abschnitte, Zähler oder Zusatzfelder.')]]);
  const people = state.participants.length, games = state.matches.length;
  states('#state-import', [people || games
    ? ['normal', [count(people, t('1 Teilnehmer'), t('{n} Teilnehmer')), count(games, t('1 Spiel'), t('{n} Spiele')), count(state.play_areas.length, t('1 Play Area'), t('{n} Play Areas'))].join(' · ')]
    : ['warn', t('Noch leer: Arbeitsmappe auswählen. Die leere Arbeitsmappe enthält alle Spalten dieses Sportprofils.')]]);
  const event = state.event;
  const days = [event?.date_from, event?.date_to !== event?.date_from && event?.date_to].filter(Boolean).join(' – ');
  states('#state-event', [
    ['normal', [event?.name, days, event?.location].filter(Boolean).join(' · ')],
    ['hint', t(event?.schedule_published ? 'Spielplan öffentlich freigegeben.' : 'Spielplan noch nicht öffentlich freigegeben.')]]);
  const areas = state.play_areas;
  states('#state-play-areas', [areas.length
    ? ['normal', [count(areas.length, t('1 Play Area'), t('{n} Play Areas')), ...areas.map(area => area.label)].join(' · ')]
    : ['warn', t('Noch keine Play Area: Arbeitsmappe einlesen (Schritt 2) oder Neuer Eintrag. Jedes Spiel braucht eine.')]]);
  states('#state-referees', [state.referees.length
    ? ['normal', count(state.referees.length, t('1 Referee'), t('{n} Referees'))]
    : ['hint', t('Keine Referees erfasst (optional).')]]);
  const checks = state.bout_record_warnings?.length || 0;
  states('#state-participants', [people
    ? ['normal', count(people, t('1 Teilnehmer'), t('{n} Teilnehmer'))]
    : ['warn', t('Noch keine Teilnehmer: Arbeitsmappe einlesen (Schritt 2) oder Neuer Eintrag.')],
    checks && ['warn', t('{n} Teilnehmer: Kampfstatistik prüfen.').replace('{n}', checks)]]);
  const finished = state.matches.filter(match => match.status === 'finished').length;
  const open = state.matches.filter(match => !match.participant_1 || !match.participant_2).length;
  states('#state-matches', [games
    ? ['normal', [count(games, t('1 Spiel'), t('{n} Spiele')), finished && t('{n} beendet').replace('{n}', finished)].filter(Boolean).join(' · ')]
    : ['warn', t('Noch keine Spiele: Arbeitsmappe einlesen (Schritt 2) oder Neuer Eintrag.')],
    open && ['hint', t('{n} mit offener Paarung.').replace('{n}', open)]]);
  // Schritt 8: was die Bedienung noch braucht, jede Warnung mit dem Schritt, der sie behebt.
  const missing = [
    !people && t('Teilnehmer fehlen: Schritt 2 oder 6.'),
    !games && t('Spielplan fehlt: Schritt 2 oder 7.'),
    !areas.length && t('Play Area fehlt: Schritt 2 oder 4.'),
    checks && t('Kampfstatistik prüfen: Schritt 6.'),
    !event?.schedule_published && t('Spielplan ist noch nicht öffentlich: Kommentatorenansicht und Grafik zeigen ihn erst nach der Freigabe.'),
  ].filter(Boolean);
  states('#state-ready', missing.length ? missing.map(text => ['warn', text])
    : [['normal', [t('Bereit'), count(games, t('1 Spiel'), t('{n} Spiele')), count(people, t('1 Teilnehmer'), t('{n} Teilnehmer')),
        t('Spielplan öffentlich freigegeben.')].join(' · ')]]);
  $('#publish-schedule').hidden = !!event?.schedule_published || !games;
  $('#to-live').classList.toggle('primary', !missing.length);
}
function section(kind, def, state) {
  const list = !!def.key;
  const field = ([key,label,type]) => `<div><label for="${kind}-${key}">${label}</label>${['people','areas'].includes(type) ? `<select name="${key}" id="${kind}-${key}" ${type === 'areas' ? 'required' : ''}>${selectOptions(type,state)}</select>` : type === 'checkbox' ? `<input name="${key}" id="${kind}-${key}" type="checkbox">` : type === 'number' ? `<input name="${key}" id="${kind}-${key}" type="number" min="1" step="1">` : `<input name="${key}" id="${kind}-${key}" type="${type === 'optional-time' ? 'time' : ['date','time'].includes(type) ? type : 'text'}" ${!type?.startsWith('optional') ? 'required' : ''} maxlength="${key === 'short_name' ? 40 : key.endsWith('logo_path') ? 500 : key === 'timezone' ? 64 : 200}">`}</div>`;
  const form = `<form data-kind="${kind}" ${list ? 'hidden' : ''}><fieldset><input name="id" type="hidden"><div class="form-grid">${def.fields.map(field).join('')}</div>${def.target ? `<div class="form-grid" id="fields-${kind}"></div>` : ''}${kind === 'matches' ? '<div id="participant-fields" class="form-grid"></div><div id="official-slots" class="form-grid"></div>' : ''}<p class="effect"></p><div class="form-buttons"><button type="submit" class="primary">${t("Speichern")}</button>${list ? `<button type="button" data-close="${kind}">${t('Schließen')}</button>` : `<button type="button" data-new="event">${t('Gespeicherten Stand laden')}</button>`}</div></fieldset></form>`;
  return `<section id="section-${kind}" class="step${def.wide ? ' step--wide' : ''}" aria-labelledby="title-${kind}"><h2 id="title-${kind}"><span class="step-no">${def.step}</span> ${def.title}${list ? ` <span class="step-count" id="count-${kind}"></span>` : ''}</h2><p class="step-purpose">${def.purpose}</p><div class="states" id="state-${kind}"></div>`
    + (list ? `<div class="edit-list" id="list-${kind}"></div><div class="step-actions"><button type="button" data-new="${kind}">${t('Neuer Eintrag')}</button></div>${form}`
      : `<details id="event-edit"><summary>${t('Angaben bearbeiten')}</summary>${form}</details>`)
    + `<p class="saved" id="saved-${kind}" role="status"></p></section>`;
}
// Formular eines Eintrags zeigen; ein neuer Eintrag oder ein anderer Eintrag ersetzt den bisherigen Entwurf.
function edit(kind, item, state = app.state) {
  fill(kind, item, state);
  const form = $(`form[data-kind="${kind}"]`);
  form.hidden = false;
  for (const button of document.querySelectorAll(`#list-${kind} [data-edit]`)) button.toggleAttribute('aria-current', button.dataset.id === item?.id);
  form.scrollIntoView({block:'nearest'});
  form.querySelector('input:not([type=hidden]), select')?.focus({preventScroll:true});
}
function close(kind) {
  const form = $(`form[data-kind="${kind}"]`);
  form.hidden = true; delete form.dataset.dirty;
  for (const button of document.querySelectorAll(`#list-${kind} [aria-current]`)) button.removeAttribute('aria-current');
}
// Stand des Eintrags beim Ausfüllen; entscheidet, ob ein Speichern nach fremden Änderungen noch gilt.
const snapshots = {};
function entry(kind, id, state = app.state) {
  return (kind === 'event' ? state.event : state[definitions[kind].key].find(item => item.id === id)) ?? null;
}
function fill(kind, item, state = app.state) {
  const form = $(`form[data-kind="${kind}"]`);
  snapshots[kind] = JSON.stringify(item ?? null);
  form.reset(); delete form.dataset.dirty; form.dataset.revision = state.revision;
  form.dataset.eventId = state.active_event_id; form.dataset.selectionToken = state.selection_token;
  form.elements.namedItem('id').value = item?.id || uuid();
  const target = definitions[kind].target;
  if (target) $(`#fields-${kind}`).innerHTML = profileFields(state, target).map(field => fieldInput(field, 'field:' + field.id, item?.fields?.[field.id])).join('');
  if (kind === 'participants' && state.bout_record_warnings?.includes(item?.id)) {
    $('#fields-participants').insertAdjacentHTML('beforeend', `<p class="security-warning">${e(t(boutTotalWarning))}</p>`);
  }
  if (kind === 'matches') {
    const officials = item?.officials || [], roles = state.event?.sport_profile?.official_roles || [];
    matchParticipantFields = new Map(Object.entries(item?.participant_fields ?? {}));
    // Imported assignments beyond three slots must remain visible and editable.
    $('#official-slots').innerHTML = Array.from({length:Math.max(3,officials.length)}, (_, index) => {
      const options = `<option value="">${t("Nicht besetzt")}</option>` + state.referees.map(referee => `<option value="${e(referee.id)}" ${referee.id === officials[index] ? 'selected' : ''}>${e(referee.name)}${referee.country_code ? ' (' + e(referee.country_code) + ')' : ''}</option>`).join('');
      const role = item?.official_roles?.[officials[index]];
      const roleSelect = roles.length ? `<label for="official-role-${index}">${t("Funktion")} ${index+1}</label><select id="official-role-${index}" name="official_role_${index}" data-official-role><option value="">—</option>${roles.map(r => `<option value="${e(r.id)}" ${r.id === role ? 'selected' : ''}>${e(roleText(r))}</option>`).join('')}</select>` : '';
      return `<div><label for="official-${index}">${t("Official")} ${index+1} (${t("optional")})</label><select id="official-${index}" name="official_slot_${index}" data-official>${options}</select>${roleSelect}</div>`;
    }).join('');
  }
  for (const [key,,type] of definitions[kind].fields) {
    const input = form.elements.namedItem(key);
    if (kind === 'event' && key === 'sport') {
      const sport = item?.sport_profile?.sport;
      input.placeholder = sport && sport !== 'generic' ? sport : '';
    }
    if (['people','areas'].includes(type)) input.innerHTML = selectOptions(type,state);
    if (type === 'checkbox') input.checked = !!item?.[key];
    else input.value = item?.[key] ?? (key === 'score_label' ? t('Score') : '');
  }
  if (kind === 'matches') {
    for (const slot of [1,2]) {
      form.querySelector(`label[for="matches-participant_${slot}"]`).textContent = slotLabel(state, slot);
    }
    showMatchParticipantFields(form, state);
    const remove = form.querySelector('[data-action="remove-match"]');
    if (remove) remove.hidden = item?.status !== 'scheduled';
  }
}
$('#forms').addEventListener('input', event => {
  const form = event.target.closest('form');
  if (!form) return;
  form.dataset.dirty = 'true';
  if (form.dataset.kind !== 'matches') return;
  const state = app.state, name = event.target.name;
  if (name === 'participant_1' || name === 'participant_2') showMatchParticipantFields(form, state);
  if (name?.startsWith('participant_field:')) {
    const slot = name.split(':')[1];
    const pid = form.elements.namedItem(`participant_${slot}`).value;
    matchParticipantFields.set(pid, readFields(form, `participant_field:${slot}:`, state, 'match_participant'));
  }
});
$('#forms').addEventListener('click', event => {
  const target = event.target.closest('button'); if (!target) return;
  if (target.dataset.new === 'event') fill('event', app.state.event);
  else if (target.dataset.new) edit(target.dataset.new, null);
  if (target.dataset.close) close(target.dataset.close);
  if (target.dataset.edit) {
    const kind = target.dataset.edit;
    edit(kind,app.state[definitions[kind].key].find(i => i.id === target.dataset.id));
  }
  if (target.dataset.action === 'remove-match' && !target.disabled) {
    const id = target.form.elements.namedItem('id').value;
    const state = app.state, match = state.matches.find(item => item.id === id);
    if (match?.status !== 'scheduled') return;
    removal = {match_id:id, revision:state.revision, event_id:state.active_event_id, selection_token:state.selection_token};
    $('#remove-match-label').textContent = matchListLabel(state, match);
    $('#remove-match-dialog').showModal();
  }
});
$('#remove-match-cancel').onclick = () => $('#remove-match-dialog').close();
$('#remove-match-confirm').onclick = async () => {
  const {match_id, revision, ...context} = removal;
  $('#remove-match-dialog').close();
  // Vor dem Senden merken: Der Neuaufbau nach dem Entfernen leert das Formular bereits.
  const shown = $('#match-editor').elements.namedItem('id').value === match_id;
  if (await app.send('config/matches/remove', {match_id}, revision, context)) {
    if (shown) close('matches');
    app.controls(); message(t('Spiel entfernt.'), 'done');
  }
};
// Freigabe mit einem Klick: speichert die Veranstaltung unverändert, nur mit freigegebenem Spielplan.
$('#publish-schedule').addEventListener('click', async () => {
  const data = {...app.state.event, schedule_published: true};
  delete data.sport_profile;
  if (await app.send('config/event', {data})) message(t('Spielplan öffentlich freigegeben.'), 'done');
});
$('#forms').addEventListener('submit', async event => {
  event.preventDefault(); const form = event.target, kind = form.dataset.kind;
  const state = app.state, target = definitions[kind].target;
  const data = Object.fromEntries([...new FormData(form)].filter(([key]) => !/^(field:|participant_field:|official_slot_|official_role_)/.test(key)));
  if (kind === 'event') {
    delete data.id;
    data.schedule_published = form.elements.namedItem('schedule_published').checked;
    data.timezone ||= null;
    data.start_time ||= null;
  }
  if (target) data.fields = readFields(form, 'field:', state, target);
  if (kind === 'matches') {
    data.participant_1 ||= null; data.participant_2 ||= null;
    data.order = data.order ? Number(data.order) : null;
    data.participant_fields = {};
    for (const slot of [1,2]) {
      const values = readFields(form, `participant_field:${slot}:`, state, 'match_participant');
      if (data[`participant_${slot}`] && Object.keys(values).length) data.participant_fields[data[`participant_${slot}`]] = values;
    }
    const slots = Array.from(form.querySelectorAll('[data-official]'));
    data.officials = slots.map(input => input.value).filter(Boolean);
    if ((state.event?.sport_profile?.official_roles || []).length) {
      data.official_roles = Object.fromEntries(slots.map((input, index) => [input.value, form.elements.namedItem(`official_role_${index}`)?.value]).filter(([referee, role]) => referee && role));
    }
  }
  // Ein Rundenwechsel oder ein anderer Eintrag erhöht die Revision, ohne diesen Eintrag zu ändern.
  // Dann gilt das Formular für den aktuellen Stand; eine Änderung am Eintrag selbst bleibt ein Konflikt.
  // Kommt der neue Stand erst mit der Ablehnung an, wird einmal mit ihm wiederholt.
  const unchanged = current => form.dataset.eventId === current.active_event_id
    && form.dataset.selectionToken === current.selection_token
    && JSON.stringify(entry(kind, form.elements.namedItem('id').value, current)) === snapshots[kind];
  const context = {event_id:form.dataset.eventId, selection_token:form.dataset.selectionToken};
  const revision = unchanged(app.state) ? app.state.revision : Number(form.dataset.revision);
  let success = await app.send(`config/${kind}`,{data},revision,context);
  if (!success && app.state.revision !== revision && unchanged(app.state)) success = await app.send(`config/${kind}`,{data},app.state.revision,context);
  if (success) {
    const needsCorrection = kind === 'participants' && app.state.bout_record_warnings?.includes(data.id);
    if (kind === 'event') fill(kind, app.state.event);
    else if (form.elements.namedItem('id').value === data.id) {
      // Ein geänderter Kampf und eine zu prüfende Kampfstatistik bleiben offen; nach einem neuen Eintrag
      // folgt der nächste leere, nach einer Änderung führt das Speichern zurück zur Liste.
      const existed = state[definitions[kind].key].some(item => item.id === data.id);
      const keepEntry = (kind === 'matches' && existed) || needsCorrection;
      if (keepEntry) fill(kind, app.state[definitions[kind].key].find(item => item.id === data.id));
      else if (existed) close(kind);
      else fill(kind, null);
    }
    savedAt[kind] = new Date().toLocaleTimeString(document.documentElement.lang, {hour:'2-digit', minute:'2-digit'});
    render(app.state); app.controls(); message(t('Gespeichert.'), 'done');
  }
  else if (Number(form.dataset.revision) !== app.state.revision) message(t('Daten wurden zwischenzeitlich geändert. Eintrag erneut aus der Liste laden, Änderungen prüfen und speichern.'));
});

// CSV-Listen (#33): Vorschau prüfen, erst danach übernehmen; die Datei bleibt bis dahin im Browser.
// Eine Arbeitsmappe (#65) enthält die CSV-Listen als Blätter; Vorschau und Übernahme sind dieselben.
const importInputs = '[data-csv], #xlsx-file';
const unknownColumn = 'Spalte ist unbekannt oder gehört nicht zum Sportprofil der Veranstaltung.';
const fold = (folded, summary, content) => folded ? `<details class="preview-list"><summary>${e(summary)}</summary>${content}</details>` : content;
const listTitle = kind => t(kind === 'event' ? 'Veranstaltung' : kind === 'participants' ? 'Teilnehmer' : 'Spielplan');
function showCsv(upload) {
  csvUpload = upload; const box = $('#csv-preview');
  if (!upload) { box.hidden = true; box.innerHTML = ''; document.querySelectorAll(importInputs).forEach(input => { input.value = ''; }); return; }
  const {kind, name, report} = upload, workbook = kind === 'xlsx', line = item => `${t('Zeile')} ${item.line}`;
  const sheets = workbook ? report.sheets : [{...report, kind}];
  const title = `<h3>${e(workbook ? t('Excel-Arbeitsmappe') : listTitle(kind))} · ${e(name)}</h3>`;
  const discard = `<button type="button" data-csv-discard>${t('Verwerfen')}</button>`;
  // Fehler einer Arbeitsmappe nennen Blatt und Zelle wie in Excel, Fehler einer CSV-Datei Zeile und Spalte.
  const where = error => (workbook ? [error.sheet, error.cell || (error.line && line(error))] : [line(error), error.column]).filter(Boolean).map(e).join(' · ');
  if (report.errors.length) {
    // Unbekannte Spalten eines Blatts stehen in einer Zeile mit ihren Namen, darunter die Abhilfe;
    // eine Zeile je Spaltenkopf nannte nur Zellen und ließ offen, was zu tun ist.
    const groups = [];
    for (const error of report.errors) {
      const group = error.message === unknownColumn && groups.find(item => item.columns && item.sheet === error.sheet);
      if (group) group.columns.push(error.column);
      else groups.push(error.message === unknownColumn ? {...error, columns:[error.column]} : error);
    }
    const item = error => error.columns
      ? `<li>${e(workbook ? error.sheet : line(error))}: ${e(errorText(error.message))} ${error.columns.map(column => `„${e(column)}“`).join(', ')}</li>`
      : `<li>${[where(error), error.value ? `„${e(error.value)}“` : ''].filter(Boolean).join(' ')}${where(error) || error.value ? ': ' : ''}${e(errorText(error.message))}</li>`;
    const remedy = groups.some(error => error.columns)
      ? `<p class="security-warning">${t('Abhilfe: Die Datei passt zu einem anderen oder neueren Sportprofil. In Schritt 1 das passende Profil aus der Bibliothek wählen, „Übernehmen“ und die Datei erneut einlesen.')} <a href="#step-profile">${t('Zu Schritt 1')}</a></p>` : '';
    box.innerHTML = title + `<p class="security-warning">${t('Die Datei enthält Fehler. Nichts wurde übernommen.')}</p><ul>${groups.map(item).join('')}</ul>${remedy}<div class="preview-actions">${discard}</div>`;
  } else {
    const changes = item => item.changes.map(c => `${e(c.column)}: „${e(c.old)}“ → „${e(c.new)}“`).join('; ');
    const sheet = report => (workbook ? `<h4>${e(report.sheet)}</h4>` : '')
      + `<p>${report.created.length} ${t('neu')} · ${report.changed.length} ${t('geändert')} · ${report.unchanged} ${t('unverändert')}</p>`
      // Neue Play Areas und Officials entstehen aus Namen im Spielplan; ein Tippfehler legte sonst unbemerkt einen zweiten Eintrag an.
      + [['play_areas', 'Neue Play Areas:'], ['referees', 'Neue Officials:']].map(([key, label]) => report[key]?.length
        ? `<p class="security-warning">${t(label)} ${report[key].map(name => `„${e(name)}“`).join(', ')}</p>` : '').join('')
      + (report.warnings?.length ? `<ul class="security-warning">${report.warnings.map(w => `<li>${line(w)} · ${e(w.id)} · ${e(t(w.message))}</li>`).join('')}</ul>` : '')
      // Änderungen sind zu prüfen und stehen offen, bei vielen zugeklappt; neue Einträge nennt die Zahl, die Namen stehen zugeklappt.
      // So bleiben „Import übernehmen“ und „Verwerfen“ auch bei 44 Teilnehmern ohne langes Scrollen erreichbar.
      + (report.changed.length ? `<p class="security-warning">${t('Geänderte Einträge werden überschrieben, auch frühere Korrekturen im Browser.')}</p>`
        + fold(report.changed.length > 10, t('{n} geänderte Einträge anzeigen').replace('{n}', report.changed.length), `<ul>${report.changed.map(item => `<li>${line(item)} · ${e(item.label)}: ${changes(item)}</li>`).join('')}</ul>`) : '')
      + (report.created.length ? fold(true, t('{n} neue Einträge anzeigen').replace('{n}', report.created.length), `<ul>${report.created.map(item => `<li>${line(item)} · ${t('neu')}: ${e(item.label)}</li>`).join('')}</ul>`) : '');
    const pending = sheets.some(report => report.created.length || report.changed.length);
    // Umbenannte Datenblätter liest der Import nicht; ohne diesen Hinweis gingen ihre Änderungen unbemerkt verloren.
    const ignored = report.ignored_sheets?.length ? `<p class="security-warning">${t('Nicht gelesene Blätter:')} ${report.ignored_sheets.map(e).join(', ')}</p>` : '';
    box.innerHTML = title + ignored + sheets.map(sheet).join('')
      + (pending ? '' : `<p>${t('Keine Änderungen.')}</p>`)
      + `<div class="preview-actions">${pending ? `<button type="button" class="primary" data-action="csv-confirm">${t('Import übernehmen')}</button>` : ''}${discard}</div>`;
  }
  box.hidden = false; box.scrollIntoView({block:'nearest'}); app.controls();
}
async function preview(kind, name, content, state) {
  // Auswahl leeren, damit dieselbe korrigierte Datei erneut gewählt werden kann; der Inhalt bleibt bis zur Übernahme hier.
  document.querySelectorAll(importInputs).forEach(other => { other.value = ''; });
  try {
    const response = await fetch(`/api/v1/${kind === 'xlsx' ? 'xlsx' : 'csv/' + kind}/preview`, {method:'POST', headers:csrfHeaders(), body:JSON.stringify({event_id:state.active_event_id, selection_token:state.selection_token, content})});
    const data = await response.json();
    if (response.status === 401) { location.replace('/login'); return; }
    if (!response.ok) { showCsv(null); message(errorText(data.detail)); return; }
    if (state.selection_token !== app.state.selection_token) return;
    showCsv({kind, name, content, report:data, context:{event_id:state.active_event_id, selection_token:state.selection_token}});
  } catch { showCsv(null); message(t(kind === 'xlsx' ? 'Datei konnte nicht geprüft werden. Verbindung und Arbeitsmappe prüfen.' : 'Datei konnte nicht geprüft werden. Verbindung und CSV-Datei prüfen.')); }
}
document.querySelectorAll(importInputs).forEach(input => input.addEventListener('change', async () => {
  const file = input.files[0], state = app.state, kind = input.dataset.csv || 'xlsx'; message('');
  if (!file || !state?.active_event_id) return;
  if (file.size > 2 * 1024 * 1024) { showCsv(null); message(t('Datei ist größer als 2 MiB.')); return; }
  let content;
  if (kind === 'xlsx') {
    // Base64 ohne data:-Präfix, wie es die API erwartet.
    content = await new Promise(resolve => { const reader = new FileReader(); reader.onload = () => resolve(reader.result.split(',')[1] || ''); reader.onerror = () => resolve(''); reader.readAsDataURL(file); });
  } else {
    try { content = new TextDecoder('utf-8', {fatal:true}).decode(await file.arrayBuffer()); }
    catch { showCsv(null); message(t('Datei ist nicht UTF-8. In Excel als „CSV UTF-8“ speichern.')); return; }
  }
  await preview(kind, file.name, content, state);
}));
$('#csv-preview').addEventListener('click', async event => {
  const button = event.target.closest('button'); if (!button || !csvUpload) return;
  if (button.dataset.csvDiscard !== undefined) { showCsv(null); message(''); return; }
  if (button.dataset.action !== 'csv-confirm') return;
  const {kind, name, content, report, context} = csvUpload;
  const success = await app.send(kind === 'xlsx' ? 'xlsx' : `csv/${kind}`, {content, preview_token:report.preview_token}, app.state.revision, context);
  showCsv(null);
  if (success && ['event','xlsx'].includes(kind)) fill('event', app.state.event);
  const sheets = kind === 'xlsx' ? report.sheets : [report], count = key => sheets.reduce((sum, sheet) => sum + sheet[key].length, 0);
  if (success) {
    savedAt.import = new Date().toLocaleTimeString(document.documentElement.lang, {hour:'2-digit', minute:'2-digit'});
    $('#saved-import').textContent = `${t('Übernommen')} ${savedAt.import} · ${name}`;
    message(`${t('Import übernommen.')} ${count('created')} ${t('neu')} · ${count('changed')} ${t('geändert')}`, 'done');
  }
});
