import { t, periodAction, periodReturn, profileText, roleText, periodText, useTerms } from './i18n.js';
import { $, escape as e, Connection, matchDateTime, matchOrder, message } from './common.js';
import { participantDetails, participantPair } from './match-summary.js';
let editPairing = false, showFinished = false, finishRevision = null, resultMode = 'finish', reopenRevision = null, periodRevision = null, resetRevision = null, selectionToken = null;
const button = (action, label, cls = '', disabled = false) => `<button data-action="${action}" class="${cls}" data-disabled="${disabled}">${label}</button>`;
const app = new Connection(render);
// Zweiter Schritt in der Spielkachel (#73): Die Bestätigungsfläche liegt deckungsgleich über der Kachel, verdeckt und
// verschiebt nichts außerhalb davon und steht vollständig im Bild. Geschlossen wartet sie außerhalb der Seite.
const confirmations = ['#finish-dialog', '#reopen-dialog', '#period-dialog', '#reset-dialog'].map(id => $(id));
const [finishDialog, reopenDialog, periodDialog, resetDialog] = confirmations;
function confirmInTile(dialog) {
  const tile = $('#current-match');
  if (!tile) return;
  tile.append(dialog); tile.classList.add('confirming'); dialog.show();
  const box = tile.getBoundingClientRect();
  if (box.top < 0 || box.top + Math.min(box.height, innerHeight) > innerHeight) tile.scrollIntoView({block:'start'});
}
for (const dialog of confirmations) dialog.addEventListener('close', () => {
  if (!confirmations.some(other => other.open)) $('#current-match')?.classList.remove('confirming');
  document.body.append(dialog);
});
// Escape wirkt wie Zurück, wie bei den Dialogen der übrigen Seiten.
document.addEventListener('keydown', event => {
  if (event.key === 'Escape') confirmations.find(dialog => dialog.open)?.close();
});
const name = (state, id, fallback = t('Noch offen')) => state.participants.find(p => p.id === id)?.name || t(fallback);
function matchInfo(state, match) {
  return `${e(matchDateTime(match))} · ${e(state.play_areas.find(a => a.id === match.play_area_id)?.label)}${match.stage ? ' · ' + e(match.stage) : ''}${match.round ? ' · ' + e(match.round) : ''}`;
}
function resultText(state, match) {
  const profile = state.live.sport_profile;
  const left = match.side_l || match.participant_1, right = match.side_r || match.participant_2;
  if (profile?.score_mode === 'none' && !profile.sets_enabled) return `${name(state,left)} – ${name(state,right)}`;
  const values = profile?.sets_enabled ? match.sets_won : match.scores;
  return `${name(state,left)} ${values[left] ?? '—'} : ${values[right] ?? '—'} ${name(state,right)}${profile?.sets_enabled ? ' · ' + profileText(profile,'sets_label') : ''}`;
}
// Bestätigtes Ergebnis aus der Live-Antwort; die Siegart steht im Profil.
function confirmedResult(state) {
  const result = state.live.result;
  if (!result) return '';
  const winner = result.winner_id ? name(state,result.winner_id) : t('Kein Sieger');
  const method = result.method ? roleText(result.method) : '';
  const votes = result.votes ? Object.entries(result.votes).map(([id,value]) => `${name(state,id)} ${value}`).join(' : ') : '';
  return [winner, method, votes].filter(Boolean).join(' · ');
}
function resultForm(state, match) {
  const profile = state.live.sport_profile, result = state.live.result;
  const sides = [state.live.left, state.live.right];
  const seconds = result?.end_time;
  return `<label for="result-winner">${t('Sieger')}</label><select id="result-winner" name="winner_id"><option value="">${t('Kein Sieger')}</option>${sides.map(p => `<option value="${e(p.id)}" ${result?.winner_id === p.id ? 'selected' : ''}>${e(p.name)}</option>`).join('')}</select>
    <label for="result-method">${t('Siegart')}</label><select id="result-method" name="method"><option value="">${t('Bitte wählen')}</option>${profile.result_methods.map(m => `<option value="${e(m.id)}" ${result?.method?.id === m.id ? 'selected' : ''}>${e(roleText(m))}</option>`).join('')}</select>
    <div class="form-grid"><div><label for="result-period">${e(profileText(profile,'period_label') || t('Abschnitt'))}</label><input id="result-period" name="end_period" type="number" min="1" max="${profile.periods}" step="1" value="${result?.end_period ?? match.period}"></div>
    <div><label for="result-time">${t('Zeit im Abschnitt (optional, mm:ss)')}</label><input id="result-time" name="end_time" pattern="[0-9]{1,2}:[0-5][0-9]" placeholder="1:35" value="${seconds == null ? '' : `${Math.floor(seconds/60)}:${String(seconds%60).padStart(2,'0')}`}"></div></div>
    ${resultMode === 'finish' ? `<p class="muted">${t('Ohne Sieger und Siegart endet das Spiel ohne Ergebnis; es lässt sich danach erfassen.')}</p>` : ''}
    <p class="muted">${t('Stimmen der Punktrichter (optional)')}</p><div class="form-grid">${sides.map((p,index) => `<div><label for="result-votes-${index}">${e(p.name)}</label><input id="result-votes-${index}" data-votes="${e(p.id)}" type="number" min="0" step="1" value="${result?.votes?.[p.id] ?? ''}"></div>`).join('')}</div>`;
}
function readResult() {
  const form = $('#result-form');
  if (!form.innerHTML) return undefined;
  if (!form.reportValidity()) return false;
  const value = name => form.elements.namedItem(name).value;
  const result = {winner_id:value('winner_id') || null, method:value('method') || null,
    end_period:value('end_period') ? Number(value('end_period')) : null};
  const details = value('end_time') || Array.from(form.querySelectorAll('[data-votes]')).some(input => input.value !== '');
  // Beim Spielende steht die Entscheidung oft noch nicht fest; dann endet das Spiel ohne Ergebnis.
  if (!result.winner_id && !result.method && resultMode === 'finish' && !details) return undefined;
  if (!result.winner_id && !result.method) { message(t('Bitte Sieger oder Siegart angeben.')); return false; }
  if (value('end_time')) { const [minutes, seconds] = value('end_time').split(':').map(Number); result.end_time = minutes*60 + seconds; }
  const votes = Object.fromEntries(Array.from(form.querySelectorAll('[data-votes]')).filter(input => input.value !== '').map(input => [input.dataset.votes, Number(input.value)]));
  if (Object.keys(votes).length) result.votes = votes;
  return result;
}
function openResultDialog(state, match, mode) {
  resultMode = mode; finishRevision = state.revision;
  const methods = state.live.sport_profile?.result_methods?.length;
  $('#finish-title').textContent = mode === 'finish' ? t('Spiel beenden?') : t('Ergebnis bearbeiten');
  $('#finish-confirm').textContent = mode === 'finish' ? t('Ergebnis bestätigen') : t('Ergebnis speichern');
  // Beenden ist kritisch (rot umrandet); das Ergebnis eines beendeten Spiels zu bearbeiten nicht.
  finishDialog.classList.toggle('critical', mode === 'finish');
  $('#finish-effect').hidden = mode !== 'finish';
  $('#final-result').textContent = resultText(state,match);
  $('#result-form').innerHTML = methods ? resultForm(state,match) : '';
  confirmInTile(finishDialog);
}
function options(state, selected) {
  return `<option value="">${t("Bitte wählen")}</option>` + state.participants.map(p => `<option value="${e(p.id)}" ${p.id === selected ? 'selected' : ''}>${e(p.name)}</option>`).join('');
}
function plannedParticipants(state, match) {
  return [1,2].map(slot => {
    const pid = match[`participant_${slot}`];
    const person = state.participants.find(p => p.id === pid);
    return {name: person?.name || match[`placeholder_${slot}`], club: person?.club,
      role: state.event.sport_profile?.roles[`participant_${slot}`],
      fields: {...person?.fields, ...match.participant_fields[pid]}};
  });
}
function plannedStart(match, resultPending = false) {
  // Fehlt das Ergebnis des beendeten Spiels, bleibt der Start möglich, aber nicht hervorgehoben.
  return match.participant_1 && match.participant_2
    ? `<button class="${resultPending ? '' : 'primary'}" data-action="start-planned" data-id="${e(match.id)}">${resultPending ? t('Ohne Ergebnis starten') : t('Spiel starten')}${match.order ? ` · #${e(match.order)}` : ''}</button>`
    : '';
}
function configureLink(match) {
  return `<a href="/config?match=${encodeURIComponent(match.id)}#match-editor">${t('Paarung, Gewicht und Reihenfolge ändern')}</a>`;
}
function render(state) {
  useTerms(state.event?.sport_profile);
  if (selectionToken !== state.selection_token) {
    editPairing = false; selectionToken = state.selection_token;
    finishDialog.close(); reopenDialog.close(); periodDialog.close(); resetDialog.close();
  }
  const match = state.matches.find(m => m.id === state.active_match_id);
  const upcoming = state.matches.filter(m => m.status === 'scheduled' && m.id !== match?.id).sort(matchOrder);
  if (finishDialog.open && state.revision !== finishRevision) {
    finishDialog.close(); message(t('Spielstand wurde geändert. Bitte Ergebnis erneut prüfen.'));
  }
  if (reopenDialog.open && state.revision !== reopenRevision) {
    reopenDialog.close(); message(t('Spielzustand wurde geändert. Bitte Anzeige prüfen.'));
  }
  if (periodDialog.open && state.revision !== periodRevision) {
    periodDialog.close(); message(t('Spielzustand wurde geändert. Bitte Abschnittswechsel erneut prüfen.'));
  }
  if (resetDialog.open && state.revision !== resetRevision) {
    resetDialog.close(); message(t('Spielzustand wurde geändert. Bitte Zurücksetzen erneut prüfen.'));
  }
  // Der Neuaufbau ersetzt die Kachel: Bestätigungen vorher herausnehmen. Eine offene übersteht ihn samt Eingaben
  // und wird danach in die neue Kachel gehängt.
  const open = confirmations.find(dialog => dialog.open);
  const focused = open?.contains(document.activeElement) ? document.activeElement : null;
  for (const dialog of confirmations) if (dialog.parentNode !== document.body) document.body.append(dialog);
  if (!state.active_event_id) {
    open?.close();
    $('#live').className = '';
    $('#live').innerHTML = `<div class="panel"><h1>${t("Veranstaltung auswählen")}</h1><p>${t("Unter")} <a href="/events">${t("Veranstaltungen")}</a> ${t("eine Veranstaltung anlegen, importieren oder auswählen.")}</p></div>`;
    return;
  }
  const liveProfile = state.event?.sport_profile ? state.live.sport_profile : null;
  // Fehlt beim beendeten Spiel noch die Entscheidung, ist ihre Erfassung der hervorgehobene nächste Schritt.
  const resultPending = match?.status === 'finished' && liveProfile?.result_methods?.length && !state.live.result;
  let current = '';
  if (match) {
    const profile = liveProfile;
    const section = profileText(profile, 'period_label');
    const pause = profileText(profile, 'break_label');
    // Zustandswort: LÄUFT statt LIVE, denn LIVE heißt im UI-Standard nachgewiesene Übertragung nach außen.
    const status = match.intermission ? pause : {scheduled:t('NÄCHSTES SPIEL'),ready:t('BEREIT'),live:t('LÄUFT'),finished:t('BEENDET')}[state.live.status];
    const level = match.intermission ? 'intermission' : resultPending ? 'pending' : state.live.status;
    let sides = '', controls = '';
    current += `<div class="panel" id="current-match">
      <div class="match-heading"><span class="status ${level}" title="${e(status)}${resultPending ? ` · ${t('Entscheidung fehlt')}` : ''}">${e(status)}${resultPending ? `<span class="status-reason"> · ${t('Entscheidung fehlt')}</span>` : ''}</span>
      ${match.order ? `<strong class="match-number">#${e(match.order)}</strong>` : ''}
      ${profile ? `<span id="period-label">${e(periodText(match.period,section))} ${t('von')} ${profile.periods}${match.intermission ? ` · <strong id="intermission-label">${e(pause)}</strong>` : ''}</span>` : ''}
      ${profile?.show_details === false ? '' : `<span class="muted match-info">${matchInfo(state, {...match, order:null})}</span>`}</div>`;
    if (profileText(profile,'hint')) current += `<p class="profile-hint muted">${e(profileText(profile,'hint'))}</p>`;
    if (match.status === 'scheduled') {
      sides += participantPair(plannedParticipants(state, match), profile);
      if (editPairing || !match.participant_1 || !match.participant_2) {
        sides += `<label for="pair-1">${e(profile?.roles?.participant_1 ? roleText(profile.roles.participant_1) : t("Teilnehmer 1 / zunächst links"))}</label><select id="pair-1">${options(state,match.participant_1)}</select><label for="pair-2">${e(profile?.roles?.participant_2 ? roleText(profile.roles.participant_2) : t("Teilnehmer 2 / zunächst rechts"))}</label><select id="pair-2">${options(state,match.participant_2)}</select>`;
      }
      controls += `<div class="stack">${editPairing ? '' : plannedStart(match)}${button('prepare',t('Paarung bestätigen'))}${button('edit-pair',t('Paarung ändern'))}${configureLink(match)}</div>`;
    } else {
      if (state.live.display.score) sides += `<p class="muted score-label">${e(profileText(profile,'score_label') || t(state.event?.score_label || 'Score'))}</p>`;
      sides += '<div class="pair">';
      for (const [side, key] of [['L','left'],['R','right']]) {
        const person = state.live[key];
        const corner = person.role?.id ? ` corner-${e(person.role.id)}` : '';
        sides += `<div class="pair-side${corner}"><div class="side">${side === 'L' ? t('LINKS') : t('RECHTS')}${person.role ? ` · <span class="participant-role" id="role-${side}">${e(roleText(person.role))}</span>` : ''}</div><div class="name" id="name-${side}">${e(person.name)}</div>`;
        sides += participantDetails(person, profile);
        if (state.live.display.score && match.status !== 'ready') sides += `<div class="score" id="score-${side}" aria-label="${t('Score')} ${side}">${person.score}</div>`;
        if (state.live.display.score && ['live','paused'].includes(match.status)) {
          sides += '<div class="score-buttons">';
          for (const step of profile?.score_steps || [1]) sides += button(`score-${side}-${step}`,`+${step}`,'add') + button(`score-${side}--${step}`,`−${step}`,'subtract',person.score < step);
          sides += '</div>';
        }
        if (state.live.display.sets) {
          sides += `<div class="sets"><strong id="sets-${side}">${person.sets_won ?? '—'}</strong> ${e(profileText(profile,'sets_label'))}</div>`;
          if (['live','paused'].includes(match.status)) sides += `<div class="sets-actions">${button(`sets-${side}-1`,'+1')}${button(`sets-${side}--1`,'−1','subtract',!(person.sets_won>0))}</div>`;
        }
        for (const counter of (profile?.counters || []).filter(c => c.enabled)) {
          const value = person.counters[counter.id], level = person.counter_states[counter.id];
          const notice = level === 'critical' ? profileText(counter,'critical_label') : level === 'warning' ? profileText(counter,'warning_label') : '';
          sides += `<div class="counter ${level}" id="counter-${side}-${e(counter.id)}"><strong><span class="counter-value">${value}</span> ${e(profileText(counter,'label'))}</strong>`;
          if (['live','paused'].includes(match.status)) sides += `<div class="counter-actions"><button data-action="counter" data-side="${side}" data-counter="${e(counter.id)}" data-delta="1" aria-label="${e(profileText(counter,'label'))} ${side} +1">+</button><button data-action="counter" data-side="${side}" data-counter="${e(counter.id)}" data-delta="-1" data-disabled="${value === 0}" aria-label="${e(profileText(counter,'label'))} ${side} −1">−</button></div>`;
          if (notice) sides += `<p class="counter-notice">${e(notice)}</p>`;
          sides += '</div>';
        }
        sides += '</div>';
      }
      sides += '</div>';
      if (match.status === 'ready') controls += `<div class="stack">${button('start',profile ? e(periodAction(1,section)) : t('Spiel starten'),'primary')}${button('switch-sides',t('Seiten tauschen'))}</div>`;
      if (['live','paused'].includes(match.status)) {
        if (state.live.display.score || state.live.display.sets) controls += button('undo',t('UNDO · letzte Punkte- / Satzaktion'),'undo',!state.can_undo);
        if (profile && match.intermission) controls += `<div class="stack period-action">${button('period-dialog',e(periodAction(match.period+1,section)),'primary')}</div>`;
        controls += '<div class="actions">';
        if (profile && match.period < profile.periods) controls += button('intermission',e(match.intermission ? periodReturn(match.period,section) : pause));
        controls += button('switch-sides',t('Seitenwechsel')) + '</div>' + button('finish-dialog',t('Spiel Ende'),'danger');
      }
      if (match.status === 'finished') {
        if (state.live.result) controls += `<p id="confirmed-result"><strong>${e(confirmedResult(state))}</strong></p>`;
        if (profile?.result_methods?.length) controls += button('result-dialog',
          resultPending ? t('Ergebnis erfassen') : t('Ergebnis bearbeiten'), resultPending ? 'primary' : '');
        controls += button('reopen-dialog',t('Spiel wieder öffnen'));
      }
    }
    current += `<div class="match-body"><div class="match-sides">${sides}</div><div class="match-controls">${controls}</div></div>`;
    if (profile?.show_officials !== false && state.live.officials.length) current += `<p id="officials" class="muted officials">${t("Officials:")} ${state.live.officials.map(referee => e(referee.name) + (referee.country_code ? ' (' + e(referee.country_code) + ')' : '')).join(' · ')}</p>`;
    if (profile?.score_mode === 'period' && match.status !== 'scheduled') {
      current += `<div class="period-history"><table><caption>${t('Abschnittspunkte')}</caption><thead><tr><th>${e(section)}</th><th>${e(name(state,match.participant_1))}</th><th>${e(name(state,match.participant_2))}</th></tr></thead><tbody>${Object.entries(match.period_scores).map(([number,values]) => `<tr><th>${number}</th><td>${values[match.participant_1]}</td><td>${values[match.participant_2]}</td></tr>`).join('')}</tbody></table></div>`;
    }
    if (match.status !== 'scheduled') current += `<div class="quiet-actions">${button('reset-dialog',t('Spiel zurücksetzen / Paarung korrigieren'),'quiet')}</div>`;
    current += '</div>';
  }
  let side = '';
  const next = upcoming[0];
  if (next) {
    const canStart = !match || match.status === 'finished';
    side += `<section class="panel" id="next-match"><h2>${t('Als Nächstes')}</h2>
      <p class="muted">${matchInfo(state,next)}</p>
      ${participantPair(plannedParticipants(state,next), state.live.sport_profile)}
      <div class="stack">${canStart ? plannedStart(next, resultPending) : ''}${configureLink(next)}</div></section>`;
  }
  if (!match || ['scheduled','finished'].includes(match.status)) {
    side += `<h2 class="list-title">${t("Nächstes Spiel auswählen")}</h2>`;
    side += upcoming.map(m => `<button class="match-item" data-action="select" data-id="${e(m.id)}"><small>${matchInfo(state,m)}</small>${e(name(state,m.participant_1,m.placeholder_1))} – ${e(name(state,m.participant_2,m.placeholder_2))}</button>`).join('');
    if (!upcoming.length) side += `<p class="muted">${t("Keine weiteren geplanten Spiele. Veranstaltungsdaten und Spielplan lassen sich in der")} <a href="/config">${t("Einrichtung")}</a> ${t("erfassen.")}</p>`;
    // Beendete Spiele lassen sich erneut auswählen und dort mit „Spiel wieder öffnen“ fortführen.
    const finished = state.matches.filter(m => m.status === 'finished' && m.id !== match?.id).sort(matchOrder);
    if (finished.length) {
      side += button('toggle-finished',`${showFinished ? t('Beendete Spiele ausblenden') : t('Beendete Spiele anzeigen')} (${finished.length})`);
      if (showFinished) side += finished.map(m => `<button class="match-item" data-action="select" data-id="${e(m.id)}"><small>${matchInfo(state,m)} · ${t('BEENDET')}</small>${e(resultText(state,m))}</button>`).join('');
    }
  }
  $('#live').className = match ? 'has-current' : '';
  $('#live').innerHTML = current + (side ? `<div class="live-side">${side}</div>` : '');
  if (open && $('#current-match')) {
    $('#current-match').append(open); $('#current-match').classList.add('confirming'); focused?.focus({preventScroll:true});
  }
  else open?.close();
}
$('#live').addEventListener('click', async event => {
  const target = event.target.closest('button[data-action]');
  if (!target || target.disabled) return;
  const action = target.dataset.action, state = app.state;
  const match = state.matches.find(m => m.id === state.active_match_id);
  if (action === 'edit-pair') { editPairing = true; render(state); app.controls(); return; }
  if (action === 'toggle-finished') { showFinished = !showFinished; render(state); app.controls(); return; }
  if (action === 'finish-dialog') { openResultDialog(state,match,'finish'); return; }
  if (action === 'result-dialog') { openResultDialog(state,match,'result'); return; }
  if (action === 'reopen-dialog') {
    reopenRevision = state.revision;
    $('#reopen-result').textContent = resultText(state,match);
    $('#reopen-result-note').hidden = !state.live.result;
    confirmInTile(reopenDialog); return;
  }
  if (action === 'period-dialog') {
    periodRevision = state.revision;
    const label = periodAction(match.period+1,profileText(state.live.sport_profile,'period_label'));
    $('#period-question').textContent = label + '?';
    $('#period-confirm').textContent = label;
    confirmInTile(periodDialog); return;
  }
  if (action === 'reset-dialog') {
    resetRevision = state.revision;
    $('#reset-match').textContent = `${match.id} · ${matchDateTime(match)} · ${state.live.play_area.label}`;
    $('#reset-result').textContent = resultText(state,match);
    // Die Phrase nur, wenn Werte verloren gehen: In BEREIT ist nichts erfasst, die Paarung wird nur wieder frei.
    const destructive = match.status !== 'ready';
    resetDialog.classList.toggle('critical', destructive);
    $('#reset-phrase-row').hidden = !destructive;
    $('#reset-phrase').value = ''; $('#reset-confirm').disabled = destructive;
    confirmInTile(resetDialog); if (destructive) $('#reset-phrase').focus(); return;
  }
  const fromPlan = action === 'select' || action === 'start-planned';
  let payload = {match_id: fromPlan ? target.dataset.id : match.id}, endpoint = action;
  if (action === 'prepare') {
    const p1 = $('#pair-1')?.value ?? match.participant_1, p2 = $('#pair-2')?.value ?? match.participant_2;
    if (!p1 || !p2 || p1 === p2) { message(t('Bitte zwei verschiedene Teilnehmer wählen.')); return; }
    Object.assign(payload, {participant_1:p1, participant_2:p2, side_l:p1, side_r:p2}); editPairing = false;
  }
  if (action.startsWith('score-') || action.startsWith('sets-')) {
    const [, kind, side, delta] = action.match(/^(score|sets)-([LR])-(-?[0-9]+)$/);
    Object.assign(payload, {side,delta:Number(delta),participant_id:state.live[side === 'L' ? 'left' : 'right'].id,control_revision:match.control_revision}); endpoint = kind;
  }
  if (action === 'counter') {
    Object.assign(payload, {participant_id:state.live[target.dataset.side === 'L' ? 'left' : 'right'].id,
      counter_id:target.dataset.counter, delta:Number(target.dataset.delta),
      control_revision:match.control_revision, period:match.period});
  }
  if (action === 'intermission') payload.intermission = !match.intermission;
  if (fromPlan) editPairing = showFinished = false;
  await app.send(`live/${endpoint}`,payload);
});
$('#result-form').onsubmit = event => event.preventDefault();
$('#finish-cancel').onclick = () => finishDialog.close();
$('#finish-confirm').onclick = async () => {
  const revision = finishRevision, result = readResult();
  if (result === false) return;
  finishDialog.close();
  const payload = {match_id:app.state.active_match_id};
  if (result) payload.result = result;
  await app.send(resultMode === 'finish' ? 'live/finish' : 'live/result',payload,revision);
};
$('#reopen-cancel').onclick = () => reopenDialog.close();
$('#reopen-confirm').onclick = async () => {
  const revision = reopenRevision;
  reopenDialog.close();
  await app.send('live/reopen',{match_id:app.state.active_match_id},revision);
};
$('#period-cancel').onclick = () => periodDialog.close();
$('#period-confirm').onclick = async () => {
  const revision = periodRevision;
  periodDialog.close();
  await app.send('live/period',{match_id:app.state.active_match_id, period:app.state.live.period+1},revision);
};
$('#reset-cancel').onclick = () => resetDialog.close();
// Zurücksetzen löscht die erfassten Werte: erst nach der Bestätigungsphrase (UI-Standard, #73).
$('#reset-phrase').oninput = () => { $('#reset-confirm').disabled = $('#reset-phrase').value.trim().toUpperCase() !== 'RESET'; };
$('#reset-confirm').onclick = async () => {
  if ($('#reset-confirm').disabled) return;
  const revision = resetRevision;
  resetDialog.close();
  const result = await app.send('live/reset',{match_id:app.state.active_match_id},revision);
  if (result) { editPairing = true; render(app.state); app.controls(); }
};
