import { profileText, roleText, t } from './i18n.js';
import { escape as e, participantPair, plannedPair } from './match-summary.js';

const title = document.querySelector('#briefing-title');
const details = document.querySelector('#briefing-event');
const status = document.querySelector('#briefing-status');
const matches = document.querySelector('#briefing-matches');
let lastContext, lastRevision;

function context(source) {
  return JSON.stringify([source.instance_id, source.event_id, source.selection_token]);
}

function matchLabel(match) {
  return [match.order ? '#' + match.order : '', match.date,
    match.time_confirmed === false ? '' : match.time?.slice(0,5), match.play_area?.label]
    .filter(Boolean).join(' · ');
}

function resultText(match, people) {
  const {result} = match;
  if (!result) return '';
  return [people.find(person => person.id === result.winner_id)?.name, roleText(result.method)]
    .filter(Boolean).join(' · ');
}

function render(live, schedule) {
  const showSchedule = matches.querySelector('details')?.open;
  const event = live.event;
  title.textContent = event?.name || t('Veranstaltung noch nicht eingerichtet');
  details.textContent = [event?.sport, event?.organizer, event?.location, event?.date_from, event?.start_time,
    event?.date_to === event?.date_from ? '' : event?.date_to].filter(Boolean).join(' · ');
  const profile = live.sport_profile;
  const current = schedule.matches.find(match => match.id === live.match_id);
  const next = schedule.matches.find(match => match.status === 'scheduled' && match !== current);
  let html = '';
  const livePair = live.left && live.right;
  if (livePair || current) {
    const people = livePair ? [live.left, live.right] : plannedPair(current);
    const labels = {scheduled: 'NÄCHSTES SPIEL', ready: 'BEREIT', live: 'LIVE', finished: 'BEENDET'};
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
      return `<li><small>${e(matchLabel(match))}</small> <strong>${e(people.map(person =>
        [roleText(person.role), person.name].filter(Boolean).join(' · ')).join(' – '))}</strong>
        ${result ? `<span>${e(result)}</span>` : ''}</li>`;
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
      status.textContent = t('Lade …');
      return;
    }
    if (liveContext !== lastContext || live.source.revision !== lastRevision) {
      render(live, schedule);
      lastContext = liveContext;
      lastRevision = live.source.revision;
    }
    status.textContent = '';
  } catch {
    status.textContent = t('Verbindung unterbrochen · letzter Stand');
  } finally {
    setTimeout(poll, 1000);
  }
}
poll();
