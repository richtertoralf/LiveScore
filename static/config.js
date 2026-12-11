import { t, roleText } from './i18n.js';
import { $, escape as e, Connection, uuid, message } from './common.js';
import { renderProfiles } from './profiles.js';
const definitions = {
  event: {title:t('Veranstaltung'), fields:[['name',t('Name')],['date_from',t('Datum von'),'date'],['date_to',t('Datum bis'),'date'],['location',t('Ort'),'optional'],['logo_path',t('Logo-Pfad'),'optional'],['score_label',t('Score-Bezeichnung')],['timezone',t('Zeitzone (optional, z. B. Europe/Berlin)'),'optional'],['schedule_published',t('Spielplan öffentlich freigeben'),'checkbox']]},
  'play-areas': {title:t('Play Areas'), key:'play_areas', fields:[['label',t('Bezeichnung (z. B. Field 1)')]]},
  participants: {title:t('Teilnehmer'), key:'participants', target:'participant', fields:[['name',t('Name')],['short_name',t('Kurzname'),'optional'],['country_code',t('Ländercode (optional, z. B. DE)'),'optional'],['club',t('Verein (optional)'),'optional'],['logo_path',t('Logo-Pfad'),'optional']]},
  referees: {title:t('Referees'), key:'referees', fields:[['name',t('Name')],['country_code',t('Ländercode (optional, z. B. DE)'),'optional']]},
  matches: {title:t('Spielplan'), key:'matches', target:'match', fields:[['order',t('Kampf- bzw. Spielnummer (optional)'),'number'],['date',t('Datum'),'date'],['time',t('Uhrzeit'),'time'],['play_area_id',t('Play Area'),'areas'],['stage',t('Turnierphase (optional, z. B. Gruppenphase)'),'optional'],['stage_label',t('Turnierphase englisch (optional)'),'optional'],['round',t('Runde / Bezeichnung'),'optional'],['round_label',t('Runde englisch (optional)'),'optional'],['participant_1',t('Teilnehmer 1'),'people'],['participant_2',t('Teilnehmer 2'),'people'],['placeholder_1',t('Platzhalter 1'),'optional'],['placeholder_2',t('Platzhalter 2'),'optional']]}
};
let initialized = false, selectionToken = null, fieldSignature = null;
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
  const input = field.type === 'choice'
    ? `<select id="${id}" name="${e(name)}"><option value="">—</option>${field.options.map(o => `<option value="${e(o.id)}" ${o.id === value ? 'selected' : ''}>${e(roleText(o))}</option>`).join('')}</select>`
    : `<input id="${id}" name="${e(name)}" type="${{number:'number',date:'date'}[field.type] || 'text'}" ${field.type === 'number' ? 'step="any"' : 'maxlength="200"'} value="${e(value ?? '')}">`;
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
function render(state) {
  renderProfiles(app, state);
  if (selectionToken !== state.selection_token) {
    if (document.querySelector('form[data-dirty]')) message(t('Veranstaltung wurde gewechselt. Ungespeicherte Formulare wurden geschlossen.'));
    initialized = false; selectionToken = state.selection_token;
  }
  const signature = JSON.stringify(state.event?.sport_profile ? [state.event.sport_profile.fields, state.event.sport_profile.official_roles] : null);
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
    $('#forms').innerHTML = Object.entries(definitions).map(([kind, def]) => `<details open><summary>${def.title}</summary><form data-kind="${kind}"><fieldset><input name="id" type="hidden"><div class="form-grid">${def.fields.map(([key,label,type]) => `<div><label for="${kind}-${key}">${label}</label>${['people','areas'].includes(type) ? `<select name="${key}" id="${kind}-${key}" ${type === 'areas' ? 'required' : ''}>${selectOptions(type,state)}</select>` : type === 'checkbox' ? `<input name="${key}" id="${kind}-${key}" type="checkbox">` : type === 'number' ? `<input name="${key}" id="${kind}-${key}" type="number" min="1" step="1">` : `<input name="${key}" id="${kind}-${key}" type="${['date','time'].includes(type) ? type : 'text'}" ${type !== 'optional' ? 'required' : ''} maxlength="${key === 'short_name' ? 40 : key === 'logo_path' ? 500 : key === 'timezone' ? 64 : 200}">`}</div>`).join('')}</div>${def.target ? `<div class="form-grid" id="fields-${kind}"></div>` : ''}${kind === 'matches' ? '<div id="participant-fields" class="form-grid"></div><div id="official-slots" class="form-grid"></div>' : ''}<button type="submit" class="primary">${t("Speichern")}</button><div class="edit-list"><button type="button" data-new="${kind}">${kind === 'event' ? t('Gespeicherten Stand laden') : t('Neuer Eintrag')}</button></div></fieldset></form><div class="edit-list" id="list-${kind}"></div></details>`).join('');
    initialized = true;
    Object.keys(definitions).forEach(kind => fill(kind, kind === 'event' ? state.event : null, state));
  }
  const active = state.matches.find(m => m.id === state.active_match_id);
  const locked = active && ['ready','live','paused'].includes(active.status);
  $('#config-status').textContent = locked ? t('Veranstaltungsdetails gesperrt: Spiel ist vorbereitet oder läuft.') : t('Änderungen werden beim Speichern sofort für alle Bediener wirksam.');
  document.querySelectorAll('#forms fieldset').forEach(f => f.disabled = !!locked);
  for (const [kind, def] of Object.entries(definitions)) {
    const form = $(`form[data-kind="${kind}"]`);
    if (!form.dataset.dirty) {
      if (kind === 'event') fill(kind, state.event, state);
      else fill(kind, state[def.key].find(item => item.id === form.elements.namedItem('id').value), state);
    }
    if (def.key) $(`#list-${kind}`).innerHTML = state[def.key].map(i => `<button type="button" data-edit="${kind}" data-id="${e(i.id)}" ${kind === 'matches' && i.status !== 'scheduled' ? 'disabled' : ''}>${i.order ? '#' + e(i.order) + ' · ' : ''}${e(i.name || i.label || `${i.date} ${i.time.slice(0,5)} · ${i.round || i.id}`)}${i.status ? ' · ' + e(t({scheduled:'NÄCHSTES SPIEL',ready:'BEREIT',live:'LIVE',paused:'LIVE',finished:'BEENDET'}[i.status])) : ''}</button>`).join('');
  }
}
function fill(kind, item, state = app.state) {
  const form = $(`form[data-kind="${kind}"]`);
  form.reset(); delete form.dataset.dirty; form.dataset.revision = state.revision;
  form.dataset.eventId = state.active_event_id; form.dataset.selectionToken = state.selection_token;
  form.elements.namedItem('id').value = item?.id || uuid();
  const target = definitions[kind].target;
  if (target) $(`#fields-${kind}`).innerHTML = profileFields(state, target).map(field => fieldInput(field, 'field:' + field.id, item?.fields?.[field.id])).join('');
  if (kind === 'matches') {
    const officials = item?.officials || [], roles = state.event?.sport_profile?.official_roles || [];
    // Kampfbezogene Werte gehören zum geplanten Teilnehmer 1 bzw. 2, nicht zur Bildschirmseite.
    $('#participant-fields').innerHTML = [1,2].flatMap(slot => profileFields(state, 'match_participant').map(field => {
      const html = fieldInput(field, `participant_field:${slot}:${field.id}`, item?.participant_fields?.[item?.[`participant_${slot}`]]?.[field.id]);
      return html.replace('</label>', ` · ${t(slot === 1 ? 'Teilnehmer 1' : 'Teilnehmer 2')}</label>`);
    })).join('');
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
    if (['people','areas'].includes(type)) input.innerHTML = selectOptions(type,state);
    if (type === 'checkbox') input.checked = !!item?.[key];
    else input.value = item?.[key] ?? (key === 'score_label' ? t('Score') : '');
  }
}
$('#forms').addEventListener('input', event => { const form = event.target.closest('form'); if (form) form.dataset.dirty = 'true'; });
$('#forms').addEventListener('click', event => {
  const target = event.target.closest('button'); if (!target) return;
  if (target.dataset.new) fill(target.dataset.new,target.dataset.new === 'event' ? app.state.event : null);
  if (target.dataset.edit) {
    const kind = target.dataset.edit;
    fill(kind,app.state[definitions[kind].key].find(i => i.id === target.dataset.id));
  }
});
$('#forms').addEventListener('submit', async event => {
  event.preventDefault(); const form = event.target, kind = form.dataset.kind;
  const state = app.state, target = definitions[kind].target;
  const data = Object.fromEntries([...new FormData(form)].filter(([key]) => !/^(field:|participant_field:|official_slot_|official_role_)/.test(key)));
  if (kind === 'event') {
    delete data.id;
    data.schedule_published = form.elements.namedItem('schedule_published').checked;
    data.timezone ||= null;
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
  const success = await app.send(`config/${kind}`,{data},Number(form.dataset.revision),{event_id:form.dataset.eventId,selection_token:form.dataset.selectionToken});
  if (success) { fill(kind,kind === 'event' ? app.state.event : null); render(app.state); app.controls(); message(t('Gespeichert.')); }
  else if (Number(form.dataset.revision) !== app.state.revision) message(t('Daten wurden zwischenzeitlich geändert. Eintrag erneut aus der Liste laden, Änderungen prüfen und speichern.'));
});
