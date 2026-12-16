import { t, roleText, errorText } from './i18n.js';
import { $, escape as e, Connection, uuid, matchDateTime, matchOrder, message } from './common.js';
import { csrfHeaders } from './auth-client.js';
import { renderProfiles } from './profiles.js';
const definitions = {
  matches: {title:t('Spielplan'), key:'matches', target:'match', fields:[['order',t('Kampf- bzw. Spielnummer (optional)'),'number'],['date',t('Datum'),'date'],['time',t('Uhrzeit'),'time'],['play_area_id',t('Play Area'),'areas'],['stage',t('Turnierphase (optional, z. B. Gruppenphase)'),'optional'],['stage_label',t('Turnierphase englisch (optional)'),'optional'],['round',t('Runde / Bezeichnung'),'optional'],['round_label',t('Runde englisch (optional)'),'optional'],['participant_1',t('Teilnehmer 1'),'people'],['participant_2',t('Teilnehmer 2'),'people'],['placeholder_1',t('Platzhalter 1'),'optional'],['placeholder_2',t('Platzhalter 2'),'optional']]},
  participants: {title:t('Teilnehmer'), key:'participants', target:'participant', fields:[['name',t('Name')],['short_name',t('Kurzname'),'optional'],['country_code',t('Ländercode (optional, z. B. DE)'),'optional'],['club',t('Verein (optional)'),'optional'],['logo_path',t('Logo-Pfad'),'optional']]},
  event: {title:t('Veranstaltung'), fields:[['name',t('Name')],['date_from',t('Datum von'),'date'],['date_to',t('Datum bis'),'date'],['start_time',t('Veranstaltungsbeginn'),'optional-time'],['location',t('Ort'),'optional'],['sport',t('Sportart'),'optional'],['organizer',t('Veranstalter'),'optional'],['logo_path',t('Logo-Pfad'),'optional'],['organizer_logo_path',t('Logo-Pfad des Veranstalters'),'optional'],['score_label',t('Score-Bezeichnung')],['timezone',t('Zeitzone (optional, z. B. Europe/Berlin)'),'optional'],['schedule_published',t('Spielplan öffentlich freigeben'),'checkbox']]},
  'play-areas': {title:t('Play Areas'), key:'play_areas', fields:[['label',t('Bezeichnung (z. B. Field 1)')]]},
  referees: {title:t('Referees'), key:'referees', fields:[['name',t('Name')],['country_code',t('Ländercode (optional, z. B. DE)'),'optional']]}
};
let initialized = false, selectionToken = null, fieldSignature = null, csvUpload = null;
let requestedMatch = new URLSearchParams(location.search).get('match');
let removal = null;
// Am Wettkampftag werden Spielplan und Teilnehmer bearbeitet; der Rest ist Einrichtung und bleibt zugeklappt.
const frequent = ['matches', 'participants'];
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
  renderProfiles(app, state);
  // Die Arbeitsmappe erscheint in der gewählten Sprache; ein Sprachwechsel lädt die Seite neu.
  $('#xlsx-current').href = `/api/v1/xlsx?language=${document.documentElement.lang}`;
  $('#xlsx-blank').href = `/api/v1/xlsx?language=${document.documentElement.lang}&blank=true`;
  if (selectionToken !== state.selection_token) {
    if (document.querySelector('form[data-dirty]')) message(t('Veranstaltung wurde gewechselt. Ungespeicherte Formulare wurden geschlossen.'));
    initialized = false; selectionToken = state.selection_token; showCsv(null);
  }
  const profile = state.event?.sport_profile;
  const signature = JSON.stringify(profile ? [profile.fields, profile.official_roles, profile.roles] : null);
  if (signature !== fieldSignature) {
    if (initialized && document.querySelector('form[data-dirty]')) message(t('Profilfelder wurden geändert. Ungespeicherte Formulare wurden geschlossen.'));
    initialized = false; fieldSignature = signature;
  }
  if (!state.active_event_id) {
    $('#forms').innerHTML = `<p>${t("Bitte unter")} <a href="/events">${t("Veranstaltungen")}</a> ${t("eine Veranstaltung anlegen, importieren oder auswählen.")}</p>`;
    $('#config-status').textContent = t('Keine Veranstaltung ausgewählt.');
    return;
  }
  if (!initialized) {
    const open = kind => document.getElementById(`section-${kind}`)?.open ?? frequent.includes(kind);
    $('#forms').innerHTML = Object.entries(definitions).map(([kind, def]) => `<details id="section-${kind}" ${open(kind) ? 'open' : ''}><summary>${def.title}</summary><form data-kind="${kind}"><fieldset><input name="id" type="hidden"><div class="form-grid">${def.fields.map(([key,label,type]) => `<div><label for="${kind}-${key}">${label}</label>${['people','areas'].includes(type) ? `<select name="${key}" id="${kind}-${key}" ${type === 'areas' ? 'required' : ''}>${selectOptions(type,state)}</select>` : type === 'checkbox' ? `<input name="${key}" id="${kind}-${key}" type="checkbox">` : type === 'number' ? `<input name="${key}" id="${kind}-${key}" type="number" min="1" step="1">` : `<input name="${key}" id="${kind}-${key}" type="${type === 'optional-time' ? 'time' : ['date','time'].includes(type) ? type : 'text'}" ${!type?.startsWith('optional') ? 'required' : ''} maxlength="${key === 'short_name' ? 40 : key.endsWith('logo_path') ? 500 : key === 'timezone' ? 64 : 200}">`}</div>`).join('')}</div>${def.target ? `<div class="form-grid" id="fields-${kind}"></div>` : ''}${kind === 'matches' ? '<div id="participant-fields" class="form-grid"></div><div id="official-slots" class="form-grid"></div>' : ''}<button type="submit" class="primary">${t("Speichern")}</button><div class="edit-list"><button type="button" data-new="${kind}">${kind === 'event' ? t('Gespeicherten Stand laden') : t('Neuer Eintrag')}</button></div></fieldset></form><div class="edit-list" id="list-${kind}"></div></details>`).join('');
    initialized = true;
    Object.keys(definitions).forEach(kind => fill(kind, kind === 'event' ? state.event : null, state));
    const form = $('form[data-kind="matches"]');
    form.id = 'match-editor';
    form.querySelector('fieldset').insertAdjacentHTML('beforeend',
      `<button type="button" data-action="remove-match" class="danger" hidden>${t('Spiel entfernen')}</button>`);
    const requested = state.matches.find(match => match.id === requestedMatch && match.status === 'scheduled');
    requestedMatch = null;
    if (requested) {
      fill('matches', requested, state);
      form.scrollIntoView();
    } else openSection();
  }
  const active = state.matches.find(m => m.id === state.active_match_id);
  const running = active && ['ready','live','paused'].includes(active.status);
  // Während eines Spiels bleiben nur dieses Spiel, seine Teilnehmer und Officials sowie Veranstaltung und Play Areas gesperrt.
  const locked = {participants:new Set(running ? [active.participant_1, active.participant_2] : []), referees:new Set(running ? active.officials : [])};
  $('#config-status').textContent = running ? t('Ein Spiel ist vorbereitet oder läuft: Veranstaltung, Play Areas sowie Teilnehmer und Officials dieses Spiels sind bis zum Spielende gesperrt.') : t('Änderungen werden beim Speichern sofort für alle Bediener wirksam.');
  document.querySelectorAll('#forms form').forEach(f => f.querySelector('fieldset').disabled = !!running && ['event','play-areas'].includes(f.dataset.kind));
  for (const [kind, def] of Object.entries(definitions)) {
    const form = $(`form[data-kind="${kind}"]`);
    if (!form.dataset.dirty) {
      if (kind === 'event') fill(kind, state.event, state);
      else fill(kind, state[def.key].find(item => item.id === form.elements.namedItem('id').value), state);
    }
    if (def.key) {
      const items = kind === 'matches' ? [...state.matches].sort(matchOrder) : state[def.key];
      $(`#list-${kind}`).innerHTML = items.map(i => {
        const label = kind === 'matches' ? matchListLabel(state, i) : i.name || i.label;
        const status = i.status ? ' · ' + t({scheduled:'NÄCHSTES SPIEL',ready:'BEREIT',live:'LIVE',paused:'LIVE',finished:'BEENDET'}[i.status]) : '';
        const warning = kind === 'participants' && state.bout_record_warnings?.includes(i.id) ? ' · ' + t('Kampfstatistik prüfen') : '';
        const disabled = (kind === 'matches' && i.status !== 'scheduled') || locked[kind]?.has(i.id);
        return `<button type="button" data-edit="${kind}" data-id="${e(i.id)}" ${disabled ? 'disabled' : ''}>${e(label + status + warning)}</button>`;
      }).join('');
    }
  }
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
  if (target.dataset.new) fill(target.dataset.new,target.dataset.new === 'event' ? app.state.event : null);
  if (target.dataset.edit) {
    const kind = target.dataset.edit;
    fill(kind,app.state[definitions[kind].key].find(i => i.id === target.dataset.id));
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
  if (await app.send('config/matches/remove', {match_id}, revision, context)) {
    if ($('#match-editor').elements.namedItem('id').value === match_id) fill('matches', null);
    app.controls(); message(t('Spiel entfernt.'));
  }
};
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
      const keepEntry = (kind === 'matches' && state.matches.some(match => match.id === data.id)) || needsCorrection;
      const saved = keepEntry ? app.state[definitions[kind].key].find(item => item.id === data.id) : null;
      fill(kind, saved);
    }
    render(app.state); app.controls(); message(t('Gespeichert.'));
  }
  else if (Number(form.dataset.revision) !== app.state.revision) message(t('Daten wurden zwischenzeitlich geändert. Eintrag erneut aus der Liste laden, Änderungen prüfen und speichern.'));
});

// CSV-Listen (#33): Vorschau prüfen, erst danach übernehmen; die Datei bleibt bis dahin im Browser.
// Eine Arbeitsmappe (#65) enthält die CSV-Listen als Blätter; Vorschau und Übernahme sind dieselben.
const importInputs = '[data-csv], #xlsx-file';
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
    box.innerHTML = title + `<p class="security-warning">${t('Die Datei enthält Fehler. Nichts wurde übernommen.')}</p><ul>${report.errors.map(error => `<li>${[where(error), error.value ? `„${e(error.value)}“` : ''].filter(Boolean).join(' ')}${where(error) || error.value ? ': ' : ''}${e(errorText(error.message))}</li>`).join('')}</ul>${discard}`;
  } else {
    const changes = item => item.changes.map(c => `${e(c.column)}: „${e(c.old)}“ → „${e(c.new)}“`).join('; ');
    const sheet = report => (workbook ? `<h4>${e(report.sheet)}</h4>` : '')
      + `<p>${report.created.length} ${t('neu')} · ${report.changed.length} ${t('geändert')} · ${report.unchanged} ${t('unverändert')}</p>`
      // Neue Play Areas und Officials entstehen aus Namen im Spielplan; ein Tippfehler legte sonst unbemerkt einen zweiten Eintrag an.
      + [['play_areas', 'Neue Play Areas:'], ['referees', 'Neue Officials:']].map(([key, label]) => report[key]?.length
        ? `<p class="security-warning">${t(label)} ${report[key].map(name => `„${e(name)}“`).join(', ')}</p>` : '').join('')
      + (report.warnings?.length ? `<ul class="security-warning">${report.warnings.map(w => `<li>${line(w)} · ${e(w.id)} · ${e(t(w.message))}</li>`).join('')}</ul>` : '')
      + (report.changed.length ? `<p class="security-warning">${t('Geänderte Einträge werden überschrieben, auch frühere Korrekturen im Browser.')}</p><ul>${report.changed.map(item => `<li>${line(item)} · ${e(item.label)}: ${changes(item)}</li>`).join('')}</ul>` : '')
      + (report.created.length ? `<ul>${report.created.map(item => `<li>${line(item)} · ${t('neu')}: ${e(item.label)}</li>`).join('')}</ul>` : '');
    const pending = sheets.some(report => report.created.length || report.changed.length);
    // Umbenannte Datenblätter liest der Import nicht; ohne diesen Hinweis gingen ihre Änderungen unbemerkt verloren.
    const ignored = report.ignored_sheets?.length ? `<p class="security-warning">${t('Nicht gelesene Blätter:')} ${report.ignored_sheets.map(e).join(', ')}</p>` : '';
    box.innerHTML = title + ignored + sheets.map(sheet).join('')
      + (pending ? `<button type="button" class="primary" data-action="csv-confirm">${t('Import übernehmen')}</button>` : `<p>${t('Keine Änderungen.')}</p>`) + discard;
  }
  box.hidden = false; $('#csv-import').open = true; app.controls();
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
  const {kind, content, report, context} = csvUpload;
  const success = await app.send(kind === 'xlsx' ? 'xlsx' : `csv/${kind}`, {content, preview_token:report.preview_token}, app.state.revision, context);
  showCsv(null);
  if (success && ['event','xlsx'].includes(kind)) fill('event', app.state.event);
  const sheets = kind === 'xlsx' ? report.sheets : [report], count = key => sheets.reduce((sum, sheet) => sum + sheet[key].length, 0);
  if (success) message(`${t('Import übernommen.')} ${count('created')} ${t('neu')} · ${count('changed')} ${t('geändert')}`);
});
