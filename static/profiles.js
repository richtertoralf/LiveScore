import {t, profileText, errorText} from './i18n.js';
import {isAdmin} from './auth-client.js';
import {$, escape as e, uuid, message} from './common.js';

// Rückfrage als Dialog wie auf allen Seiten, nicht als Browser-Rückfrage (#79); Zurück und Escape verneinen.
function ask(question, action) {
  const dialog = $('#profile-dialog');
  $('#profile-dialog-title').textContent = question;
  $('#profile-dialog-confirm').textContent = action;
  return new Promise(resolve => {
    const done = answer => { dialog.onclose = null; dialog.close(); resolve(answer); };
    $('#profile-dialog-confirm').onclick = () => done(true);
    $('#profile-dialog-cancel').onclick = () => done(false);
    dialog.onclose = () => resolve(false);
    dialog.showModal();
  });
}

const languages = ['de','en','cs'];
let library = null, source = 'event', selection = null, dirty = false, loading = false;
let eventProfileSignature = null, quickPick = null;
let draft = null, formRevision = null, formContext = null, formLibraryRevision = null;
const structure = p => [p?.periods || 1, (p?.counters || []).map(c => [c.id,c.reset_each_period]).sort(), p?.score_mode || 'total', p?.sets_enabled || false];
const sameStructure = (a,b) => JSON.stringify(structure(a)) === JSON.stringify(structure(b));
function fresh() {
  return {sport:'generic',ruleset:'',periods:1,period_label:'Abschnitt',counters:[],score_mode:'total',score_steps:[1],sets_enabled:false,roles:{},show_details:true,show_officials:true,match_term:'match',
    translations:Object.fromEntries(languages.map(lang => [lang,{name:'',period_label:{de:'Abschnitt',en:'Period',cs:'Část'}[lang],break_label:{de:'Pause zwischen Abschnitten',en:'Break between periods',cs:'Přestávka mezi částmi'}[lang],hint:'',score_label:'',sets_label:{de:'Gewonnene Sätze',en:'Sets won',cs:'Vyhrané sety'}[lang]}]))};
}
function languageInputs(labels, fields, prefix) {
  return `<div class="profile-languages">${languages.map(lang => `<section><h3>${lang.toUpperCase()}</h3>${fields.map(([key,title,required]) => `<label for="${prefix}-${lang}-${key}">${t(title)}</label><input id="${prefix}-${lang}-${key}" data-profile-language="${lang}" data-text="${key}" value="${e(labels?.[lang]?.[key])}" ${required ? 'required' : ''} maxlength="${key === 'hint' ? 500 : 200}">`).join('')}</section>`).join('')}</div>`;
}
function read() {
  if (!draft) return;
  const form = $('#profile-form');
  draft.periods = Number(form.querySelector('[name=periods]').value);
  draft.score_mode = form.querySelector('[name=score_mode]').value;
  draft.score_steps = form.querySelector('[name=score_steps]').value.split(',').map(s => Number(s.trim()));
  draft.match_term = form.querySelector('[name=match_term]').value;
  for (const key of ['sets_enabled','show_details','show_officials']) draft[key] = form.querySelector(`[name=${key}]`).checked;
  draft.roles = form.querySelector('[name=roles_enabled]').checked ? Object.fromEntries(['participant_1','participant_2'].map((role,index) => [role,{id:draft.roles[role]?.id || uuid(),labels:Object.fromEntries(languages.map(lang => [lang,form.querySelector(`#role-${index}-${lang}-label`).value.trim()]))}])) : {};
  for (const input of form.querySelectorAll('#profile-texts input')) draft.translations[input.dataset.profileLanguage][input.dataset.text] = input.value.trim();
  draft.period_label = draft.translations.de.period_label || draft.period_label;
  for (const card of form.querySelectorAll('[data-counter-id]')) {
    const counter = draft.counters.find(c => c.id === card.dataset.counterId);
    counter.enabled = card.querySelector('[name=enabled]').checked;
    counter.reset_each_period = card.querySelector('[name=reset_each_period]').checked;
    for (const key of ['warning_at','critical_at']) counter[key] = card.querySelector(`[name=${key}]`).value === '' ? null : Number(card.querySelector(`[name=${key}]`).value);
    for (const input of card.querySelectorAll('[data-text]')) counter.translations[input.dataset.profileLanguage][input.dataset.text] = input.value.trim();
    for (const key of ['label','warning_label','critical_label']) counter[key] = counter.translations.de[key] || (key === 'label' ? counter.label : '');
  }
  for (const card of form.querySelectorAll('[data-field-id]')) {
    const field = draft.fields.find(f => f.id === card.dataset.fieldId);
    field.public = card.querySelector('[name=public]').checked;
    for (const input of card.querySelectorAll(':scope > .profile-languages [data-text]')) field.translations[input.dataset.profileLanguage].label = input.value.trim();
    for (const box of card.querySelectorAll('[data-option-id]')) {
      const option = field.options.find(o => o.id === box.dataset.optionId);
      for (const input of box.querySelectorAll('[data-text]')) option.labels[input.dataset.profileLanguage] = input.value.trim();
    }
  }
  for (const card of form.querySelectorAll('[data-choice]')) {
    const item = draft[card.dataset.choice].find(c => c.id === card.dataset.choiceId);
    for (const input of card.querySelectorAll('[data-text]')) item.labels[input.dataset.profileLanguage] = input.value.trim();
  }
}
const choiceLabels = item => Object.fromEntries(languages.map(lang => [lang,{label:item.labels[lang]}]));
// Profilfelder, Siegarten und Funktionen: Texte und Sichtbarkeit sind änderbar, die IDs nicht.
function profileValues() {
  if (!draft.fields?.length && !draft.result_methods?.length && !draft.official_roles?.length) return '';
  const choices = (key, title) => draft[key]?.length ? `<h3>${t(title)}</h3>${draft[key].map((item,index) => `<article class="profile-counter" data-choice="${key}" data-choice-id="${e(item.id)}"><h4>${e(item.id)}</h4>${languageInputs(choiceLabels(item),[['label','Bezeichnung',true]],`${key}-${index}`)}</article>`).join('')}` : '';
  return `<h2>${t('Profilfelder')}</h2><p class="muted">${t('Bezeichnungen und Sichtbarkeit sind änderbar. Nicht öffentliche Werte erscheinen nie in der Live-API oder im Spielplan.')}</p>
    <div id="profile-fields">${(draft.fields || []).map((field,index) => `<article class="profile-counter" data-field-id="${e(field.id)}"><h3>${e(field.id)}${field.unit ? ' (' + e(field.unit) + ')' : ''}</h3>
      ${languageInputs(field.translations,[['label','Bezeichnung',true]],`field-${index}`)}
      <label class="checkbox"><input name="public" type="checkbox" ${field.public ? 'checked' : ''}>${t('Öffentlich anzeigen')}</label>
      ${(field.options || []).map((option,o) => `<div data-option-id="${e(option.id)}"><h4>${e(option.id)}</h4>${languageInputs(choiceLabels(option),[['label','Bezeichnung',true]],`field-${index}-option-${o}`)}</div>`).join('')}</article>`).join('')}</div>
    ${choices('result_methods','Siegarten')}${choices('official_roles','Funktionen der Officials')}`;
}
// Der Bereich wird bei jeder Änderung neu aufgebaut; aufgeklappt bleibt, was der Bediener aufgeklappt hat.
// Bearbeiten ist selten: Der Editor ist zugeklappt, auch ohne Veranstaltung (dann nur die Bibliothek).
function expanded() {
  const current = $('#profile-editor');
  return current ? current.open : location.hash === '#profile-editor';
}
// Zum Einrichten genügt die Wahl eines Bibliotheksprofils: eine Zeile mit Auswahl und Knopf.
// Der Editor mit allen Texten in DE/EN/CS bleibt für die Profilpflege zugeklappt darunter.
const counts = p => [p?.fields?.length || 0, p?.result_methods?.length || 0, p?.official_roles?.length || 0];
function quickChoice(state) {
  if (!state.event || !library?.profiles.length) return '';
  const current = state.event.sport_profile;
  const name = p => profileText(p, 'name');
  // Gleichnamiges Bibliotheksprofil mit mehr Feldern, Ergebnisarten oder Funktionen: die Veranstaltung hat eine ältere Kopie.
  const match = current && library.profiles.find(p => p.profile.sport === current.sport && name(p.profile) === name(current));
  const older = match && counts(match.profile).some((n, i) => n > counts(current)[i]);
  // Kopie von vor 0.4.2: Die Bibliothek sagt „Kampf“, die Veranstaltung noch „Spiel“.
  const wording = match && (current.match_term || 'match') === 'match' && match.profile.match_term === 'bout';
  const hint = older ? `<p class="state state--warn">${e(t('Die Bibliothek hat eine neuere Fassung dieses Profils ({library} statt {event} Zusatzfelder). „Übernehmen“ aktualisiert die Veranstaltung.')
    .replace('{library}', counts(match.profile)[0]).replace('{event}', counts(current)[0]))}</p>`
    : wording ? `<p class="state state--warn">${e(t('Die Bibliothek sagt „Kampf“ statt „Spiel“. „Übernehmen“ aktualisiert die Veranstaltung.'))}</p>` : '';
  // Eine begonnene Auswahl übersteht den Neuaufbau bei jeder Zustandsänderung.
  const picked = library.profiles.some(p => p.id === quickPick) ? quickPick : match?.id;
  const options = library.profiles.map(p => `<option value="${e(p.id)}" ${p.id === picked ? 'selected' : ''}>${e(name(p.profile))}</option>`).join('');
  return `<form id="profile-quick" class="profile-quick">${hint}<label for="profile-choice">${t('Profil aus der Bibliothek')}</label>
    <div class="inline-row"><select id="profile-choice" required><option value="">${t('Sportprofil wählen')}</option>${options}</select>
    <button type="submit" class="primary" data-action="profile-quick">${t('Übernehmen')}</button></div>
    <p class="effect">${t('Wirkt sofort: Ersetzt das Profil dieser Veranstaltung durch eine Kopie aus der Bibliothek. Teilnehmer, Spielplan und Ergebnisse bleiben erhalten; passt ein vorhandener Wert nicht zum neuen Profil, wird nichts geändert.')}</p></form>`;
}
function bindQuick(app, state) {
  const quick = $('#profile-quick');
  if (!quick) return;
  $('#profile-choice').onchange = event => { quickPick = event.target.value; };
  quick.onsubmit = async event => {
    event.preventDefault();
    const entry = library?.profiles.find(p => p.id === $('#profile-choice').value);
    if (!entry) return;
    const used = state.matches.some(m => m.status !== 'scheduled');
    if (used && !sameStructure(state.event.sport_profile, entry.profile)) {
      message(t('Die Profilstruktur ist bereits verwendet. Nur Bezeichnungen und Anzeigeoptionen übernehmen.')); return;
    }
    const context = {event_id:state.active_event_id, selection_token:state.selection_token};
    if (await app.send('config/sport-profile', {data:{sport_profile:structuredClone(entry.profile)}}, state.revision, context)) {
      quickPick = null;
      if (isAdmin()) { source = 'event'; load(app); }
      message(`${t('Sportprofil übernommen:')} ${profileText(entry.profile, 'name')}`, 'done');
    }
  };
}
function editor(app) {
  const state = app.state;
  const used = state.matches.some(m => m.status !== 'scheduled');
  const structureLocked = source === 'event' && used;
  const selectedEntry = library?.profiles.find(p => 'library:'+p.id === source);
  $('#profile-management').innerHTML = quickChoice(state) + `<details id="profile-editor" ${expanded() ? 'open' : ''}><summary>${state.event ? t('Profil im Detail bearbeiten (Texte DE/EN/CS, Felder, Zähler)') : t('Profilbibliothek bearbeiten')}</summary>
    <p class="muted">${t('Die Bibliothek ist unabhängig von Veranstaltungen. Beim Übernehmen wird eine eigene Kopie gespeichert.')}</p>
    <label for="profile-source">${t('Profil auswählen')}</label><select id="profile-source">
      ${state.event ? `<option value="event">${t('Profil dieser Veranstaltung')}</option>` : ''}
      <option value="new">${t('Neues Profil')}</option><option value="none">${t('Ohne Sportprofil')}</option>
      ${(library?.profiles || []).map(p => `<option value="library:${e(p.id)}">${e(profileText(p.profile,'name'))}</option>`).join('')}
      ${(library?.event_profiles || []).filter(p => p.id !== state.active_event_id).map(p => `<option value="event:${e(p.id)}">${e(p.event_name)} · ${e(profileText(p.profile,'name'))}</option>`).join('')}</select>
    <p id="profile-status" class="muted">${used ? t('Erfassungsstruktur bereits verwendet. Bezeichnungen und Anzeigeoptionen bleiben bearbeitbar.') : t('Alle Profilfelder sind vor der Vorbereitung des ersten Spiels bearbeitbar.')}</p>
    <form id="profile-form"><fieldset id="profile-edit">
      ${draft ? `<fieldset data-profile-structure><label for="profile-periods">${t('Anzahl der Abschnitte')}</label><input id="profile-periods" name="periods" type="number" min="1" step="1" required value="${draft.periods}"></fieldset>
      <fieldset data-profile-structure><label for="profile-score-mode">${t('Punkteerfassung')}</label><select id="profile-score-mode" name="score_mode">${[['total','Fortlaufender Punktestand'],['period','Punkte je Abschnitt'],['none','Kein Punktestand']].map(([value,label]) => `<option value="${value}" ${draft.score_mode===value ? 'selected' : ''}>${t(label)}</option>`).join('')}</select>
      <label class="checkbox"><input name="sets_enabled" type="checkbox" ${draft.sets_enabled ? 'checked' : ''}>${t('Gewonnene Sätze manuell erfassen')}</label></fieldset>
      <label for="profile-score-steps">${t('Punkteschritte (z. B. 1, 2)')}</label><input id="profile-score-steps" name="score_steps" required pattern="[0-9]+([ ]*,[ ]*[0-9]+)*" value="${draft.score_steps.join(', ')}">
      <label for="profile-match-term">${t('Begriff in den Oberflächen')}</label><select id="profile-match-term" name="match_term">${[['match','Spiel'],['bout','Kampf']].map(([value,label]) => `<option value="${value}" ${(draft.match_term || 'match')===value ? 'selected' : ''}>${t(label)}</option>`).join('')}</select>
      <label class="checkbox"><input name="show_details" type="checkbox" ${draft.show_details ? 'checked' : ''}>${t('Spielplanangaben in der Bedienung anzeigen')}</label>
      <label class="checkbox"><input name="show_officials" type="checkbox" ${draft.show_officials ? 'checked' : ''}>${t('Officials in der Bedienung anzeigen')}</label>
      <label class="checkbox"><input name="roles_enabled" type="checkbox" ${Object.keys(draft.roles).length ? 'checked' : ''}>${t('Feste Rollen für Teilnehmer 1 und 2')}</label>
      <div id="profile-roles">${['participant_1','participant_2'].map((role,index) => `<h3>${t(index===0 ? 'Teilnehmer 1' : 'Teilnehmer 2')}</h3>${languageInputs(Object.fromEntries(languages.map(lang => [lang,{label:draft.roles[role]?.labels?.[lang] || ''}])),[['label','Rollenbezeichnung',false]],`role-${index}`)}`).join('')}</div>
      <div id="profile-texts">${languageInputs(draft.translations,[['name','Profilname',true],['period_label','Abschnittsbezeichnung',true],['break_label','Pausenbezeichnung',true],['hint','Hinweis (optional)',false],['score_label','Punktebezeichnung',false],['sets_label','Satzstandbezeichnung',false]],'profile')}</div>
      <h2>${t('Zähler')}</h2><p class="muted">${t('Anzeigegrenzen ändern nur die Hervorhebung. Werte werden nicht begrenzt und keine Regeln ausgewertet.')}</p>
      <div id="profile-counters">${draft.counters.map((counter,index) => `<article class="profile-counter" data-counter-id="${e(counter.id)}"><h3>${t('Zähler')} ${index+1}</h3>
        ${languageInputs(counter.translations,[['label','Bezeichnung',true],['warning_label','Warnhinweis',false],['critical_label','Kritischer Hinweis',false]],`counter-${index}`)}
        <div class="form-grid"><div><label for="counter-${index}-warning_at">${t('Warnschwelle (optional)')}</label><input id="counter-${index}-warning_at" name="warning_at" type="number" min="0" step="1" value="${counter.warning_at ?? ''}"></div><div><label for="counter-${index}-critical_at">${t('Kritische Schwelle (optional)')}</label><input id="counter-${index}-critical_at" name="critical_at" type="number" min="0" step="1" value="${counter.critical_at ?? ''}"></div></div>
        <label class="checkbox"><input name="enabled" type="checkbox" ${counter.enabled ? 'checked' : ''}>${t('Zähler anzeigen und bedienen')}</label>
        <fieldset data-profile-structure><label class="checkbox"><input name="reset_each_period" type="checkbox" ${counter.reset_each_period ? 'checked' : ''}>${t('Beim nächsten Abschnitt auf null setzen')}</label><button type="button" data-profile="remove-counter" data-id="${e(counter.id)}">${t('Zähler entfernen')}</button></fieldset></article>`).join('')}</div>
      <fieldset data-profile-structure><button type="button" data-profile="add-counter">${t('Zähler hinzufügen')}</button></fieldset>${profileValues()}` : `<p>${t('Ohne Sportprofil wird ein Wettkampf ohne zusätzliche Abschnittssteuerung und Zähler erfasst.')}</p>`}
      <p class="effect">${t('„Für Veranstaltung übernehmen“ wirkt sofort für diese Veranstaltung; die Bibliothek bleibt unverändert. „In Bibliothek speichern“ ändert keine Veranstaltung.')}</p>
      <div class="stack profile-buttons"><button type="submit" class="primary" id="profile-apply" data-disabled="${!state.event}">${t('Für Veranstaltung übernehmen')}</button>
      ${draft ? `<button type="button" data-profile="save" data-action="profile-save">${selectedEntry ? t('Bibliotheksprofil speichern') : t('In Bibliothek speichern')}</button>` : ''}
      ${selectedEntry ? `<button type="button" data-profile="copy">${t('Als neues Profil bearbeiten')}</button><button type="button" data-profile="delete" data-action="profile-delete">${t('Aus Bibliothek löschen')}</button>` : ''}
      <button type="button" data-profile="reload">${t('Gespeicherten Stand laden')}</button></div></fieldset></form></details>`;
  $('#profile-source').value = source;
  $('#profile-form').querySelectorAll('[data-profile-structure]').forEach(f => f.disabled = structureLocked);
  bindQuick(app, state);
  const roleControls = () => {
    if (!draft) return;
    const enabled = $('#profile-form [name=roles_enabled]').checked;
    $('#profile-roles').hidden = !enabled;
    $('#profile-roles').querySelectorAll('input').forEach(input => input.required = enabled);
  };
  roleControls();
  $('#profile-form').oninput = () => { dirty = true; roleControls(); };
  $('#profile-source').onchange = async event => {
    const next = event.target.value; event.target.value = source;
    if (dirty && !await ask(t('Ungespeicherte Profiländerungen verwerfen?'), t('Verwerfen'))) return;
    source = next; load(app);
  };
  $('#profile-form').onsubmit = async event => {
    event.preventDefault(); read();
    if (used && !sameStructure(state.event.sport_profile,draft)) {
      message(t('Die Profilstruktur ist bereits verwendet. Nur Bezeichnungen und Anzeigeoptionen übernehmen.')); return;
    }
    if (await app.send('config/sport-profile',{data:{sport_profile:draft}},formRevision,formContext)) {
      source = 'event'; load(app); message(t('Sportprofil für diese Veranstaltung gespeichert. Die Bibliothek bleibt unverändert.'));
    }
  };
  $('#profile-form').onclick = async event => {
    const button = event.target.closest('[data-profile]'); if (!button || button.disabled) return;
    const action = button.dataset.profile;
    if (action === 'reload') { if (!dirty || await ask(t('Ungespeicherte Profiländerungen verwerfen?'), t('Verwerfen'))) load(app); return; }
    if (action === 'delete') {
      if (!await ask(t('Profil aus der Bibliothek löschen? Veranstaltungskopien bleiben erhalten.'), t('Aus Bibliothek löschen'))) return;
      if (await app.send('sport-profiles/delete',{id:selectedEntry.id},formLibraryRevision)) { source = 'new'; await fetchLibrary(); load(app); }
      return;
    }
    read();
    if (action === 'save') {
      if (!$('#profile-form').reportValidity()) return;
      const id = selectedEntry?.id || uuid();
      if (await app.send('sport-profiles/save',{id,profile:draft},formLibraryRevision)) {
        source = 'library:'+id; await fetchLibrary(); load(app); message(t('Bibliotheksprofil gespeichert. Veranstaltungskopien bleiben unverändert.'));
      }
      return;
    }
    if (action === 'copy') source = 'new';
    if (action === 'remove-counter') draft.counters = draft.counters.filter(c => c.id !== button.dataset.id);
    if (action === 'add-counter') draft.counters.push({id:uuid(),label:'Counter',scope:'participant',enabled:true,reset_each_period:true,warning_at:null,critical_at:null,warning_label:'',critical_label:'',translations:Object.fromEntries(languages.map(lang => [lang,{label:'',warning_label:'',critical_label:''}]))});
    dirty = true; editor(app); app.controls();
  };
}
function load(app) {
  const state = app.state;
  // The public live profile omits private field definitions; the event copy keeps all of them.
  const eventProfile = state.live.sport_profile && {...state.live.sport_profile, fields:state.event?.sport_profile?.fields || []};
  draft = source === 'none' ? null : source === 'event' ? eventProfile || fresh() : library?.profiles.find(p => 'library:'+p.id === source)?.profile || library?.event_profiles.find(p => 'event:'+p.id === source)?.profile || fresh();
  draft = draft ? structuredClone(draft) : null;
  formRevision = state.revision; formLibraryRevision = library.revision; formContext = {event_id:state.active_event_id,selection_token:state.selection_token};
  dirty = false; editor(app); app.controls();
}
async function fetchLibrary() {
  const response = await fetch('/api/v1/sport-profiles');
  if (!response.ok) { message(errorText((await response.json()).detail)); return; }
  library = await response.json();
}
export function renderProfiles(app, state) {
  if (selection !== state.selection_token) quickPick = null;
  if (!isAdmin()) {
    // Bediener wählen ein Bibliotheksprofil und übernehmen es unverändert (#64). Die Pflege der Profile
    // bleibt sichtbar und mit Grund gesperrt: Profile pflegt nur der Admin.
    selection = state.selection_token;
    if ((!library || library.revision !== state.profile_library_revision) && !loading) {
      loading = true;
      fetchLibrary().then(() => { if (library) renderProfiles(app, app.state); })
        .catch(() => message(t('Profilbibliothek konnte nicht geladen werden.'))).finally(() => { loading = false; });
    }
    $('#profile-management').innerHTML = quickChoice(state)
      + `<p class="step-actions"><button type="button" disabled>${t('Profil im Detail bearbeiten')}</button> <span class="lock">${t('nur Admin')}</span></p>`;
    bindQuick(app, state);
    return;
  }
  const changedEvent = selection !== state.selection_token;
  if (changedEvent) {
    if (dirty) message(t('Veranstaltung wurde gewechselt. Ungespeicherte Formulare wurden geschlossen.'));
    selection = state.selection_token; source = state.event ? 'event' : 'new'; dirty = false;
  }
  const signature = JSON.stringify(state.catalog.items.map(item => [item.id,item.event?.sport_profile]));
  if ((!library || library.revision !== state.profile_library_revision || signature !== eventProfileSignature) && !loading) {
    loading = true;
    fetchLibrary().then(() => {
      if (library) {
        eventProfileSignature = signature;
        if (!dirty || !$('#profile-form')) load(app);
      }
    }).catch(() => message(t('Profilbibliothek konnte nicht geladen werden.'))).finally(() => { loading = false; });
  } else if (library && !dirty) load(app);
  // The form is not rebuilt during concurrent edits; its saved revision detects conflicts.
}
