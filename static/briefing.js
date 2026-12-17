import { profileText, roleText, t, useTerms } from './i18n.js';
import { escape as e, participantPair, plannedPair } from './match-summary.js';

const title = document.querySelector('#briefing-title');
const details = document.querySelector('#briefing-event');
const status = document.querySelector('#briefing-status');
const matches = document.querySelector('#briefing-matches');
const activeEvent = document.querySelector('#active-event-name');
let lastContext, lastRevision, lastSeen;
const clock = time => time.toLocaleTimeString(document.documentElement.lang, {hour:'2-digit', minute:'2-digit', second:'2-digit', hourCycle:'h23'});
function showStatus(state, text) {
  status.textContent = text; status.title = text; status.className = `connection ${state}`;
}

function context(source) {
  return JSON.stringify([source.instance_id, source.event_id, source.selection_token]);
}

function matchLabel(match) {
  return [match.order ? '#' + match.order : '', day(match.date),
    match.time_confirmed === false ? '' : match.time?.slice(0,5), match.play_area?.label]
    .filter(Boolean).join(' · ');
}

function resultText(match, people) {
  const {result} = match;
  if (!result) return '';
  return [people.find(person => person.id === result.winner_id)?.name, roleText(result.method)]
    .filter(Boolean).join(' · ');
}

function day(value) {
  return value ? new Date(value + 'T12:00:00').toLocaleDateString(document.documentElement.lang) : '';
}

function render(live, schedule) {
  useTerms(live?.sport_profile);
  const toggle = matches.querySelector('details');
  const showSchedule = toggle ? toggle.open : matchMedia('(min-width: 60rem)').matches;
  const event = live.event;
  const profile = live.sport_profile;
  title.textContent = event?.name || t('Veranstaltung noch nicht eingerichtet');
  activeEvent.textContent = event?.name || t('Keine ausgewählt');
  // Ohne eigene Angabe trägt die Veranstaltung die Kennung des Profils; angezeigt wird dessen Name.
  const sport = event?.sport && event.sport === profile?.sport ? profileText(profile, 'name') || event.sport : event?.sport;
  details.textContent = [sport, event?.organizer, event?.location, day(event?.date_from), event?.start_time,
    event?.date_to === event?.date_from ? '' : day(event?.date_to)].filter(Boolean).join(' · ');
  const current = schedule.matches.find(match => match.id === live.match_id);
  const next = schedule.matches.find(match => match.status === 'scheduled' && match !== current);
  let html = '';
  const livePair = live.left && live.right;
  if (livePair || current) {
    const people = livePair ? [live.left, live.right] : plannedPair(current);
    const labels = {scheduled: 'NÄCHSTES SPIEL', ready: 'BEREIT', live: 'LÄUFT', finished: 'BEENDET'};
    const label = live.period_info?.intermission ? profileText(profile, 'break_label')
      : t(labels[live.status]);
    const period = live.status === 'live' && live.period
      ? `${profileText(profile,'period_label')} ${live.period}` : '';
    const result = resultText(live, people);
    html += `<section class="panel" id="briefing-current"><h2>${t('Aktuell')}</h2>
      <p class="muted">${e([current ? matchLabel(current) : matchLabel(live), label, period].filter(Boolean).join(' · '))}</p>
      ${participantPair(people, profile)}${result ? `<p><strong>${e(result)}</strong></p>` : ''}</section>`;
  }
  if (next) {
    html += `<section class="panel" id="briefing-next"><h2>${t('Als Nächstes')}</h2>
      <p class="muted">${e(matchLabel(next))}</p>${participantPair(plannedPair(next), profile)}</section>`;
  }
  if (!schedule.published && event) html += `<p>${t('Der Spielplan ist noch nicht freigegeben.')}</p>`;
  if (schedule.matches.length) {
    html += `<details ${showSchedule ? 'open' : ''}><summary>${t('Spielplan')}</summary><ol class="briefing-schedule">${schedule.matches.map(match => {
      const people = plannedPair(match), result = resultText(match, people);
      // Ecken stehen in fester Reihenfolge; für Kommentatoren ist der Verein aufschlussreicher.
      return `<li><small>${e(matchLabel(match))}</small> <span>${people.map(person =>
        `<strong>${e(person.name || t('Noch offen'))}</strong>${person.club ? ` <small>(${e(person.club)})</small>` : ''}`).join(' – ')}</span>
        ${result ? `<span class="briefing-result">${e(result)}</span>` : ''}</li>`;
    }).join('')}</ol></details>`;
  }
  matches.innerHTML = html;
}

async function poll() {
  try {
    const replies = await Promise.all(['live', 'schedule'].map(path =>
      fetch('/api/v1/' + path, {signal: AbortSignal.timeout(5000)})));
    if (replies.some(reply => !reply.ok)) throw new Error('HTTP');
    const [live, schedule] = await Promise.all(replies.map(reply => reply.json()));
    const liveContext = context(live.source), scheduleContext = context(schedule.source);
    if (liveContext !== scheduleContext || live.source.revision !== schedule.source.revision) {
      if (liveContext !== lastContext || scheduleContext !== lastContext) {
        title.textContent = details.textContent = matches.innerHTML = '';
        lastContext = lastRevision = undefined;
      }
      showStatus('waiting', t('Lade …'));
      return;
    }
    if (liveContext !== lastContext || live.source.revision !== lastRevision) {
      render(live, schedule);
      lastContext = liveContext;
      lastRevision = live.source.revision;
    }
    // Quellenzustand als Wort mit der Uhrzeit der letzten Daten, wie im Kopfband der Bedienung.
    lastSeen = new Date();
    showStatus('online', `${t('Verbunden')} · ${clock(lastSeen)}`);
  } catch {
    showStatus('offline', t('Verbindung unterbrochen · letzter Stand') + (lastSeen ? ` ${clock(lastSeen)}` : ''));
  } finally {
    setTimeout(poll, 1000);
  }
}
poll();
