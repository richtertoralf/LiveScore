import { roleText, t } from './i18n.js';

export const escape = value => String(value ?? '').replace(/[&<>"']/g,
  character => ({'&':'&amp;', '<':'&lt;', '>':'&gt;', '"':'&quot;', "'":'&#39;'}[character]));

const summaryFields = ['weigh_in', 'planned_weight', 'total_bouts', 'wins', 'losses', 'draws', 'record'];

export function participantDetails(person, profile) {
  const fields = person?.fields ?? {};
  const structured = ['total_bouts', 'wins', 'losses', 'draws'].some(key => fields[key] != null);
  const stats = summaryFields.flatMap(key => {
    const definition = profile?.fields.find(field => field.id === key && field.public);
    if (!definition || fields[key] == null || (key === 'record' && structured)) return [];
    const labels = Object.fromEntries(Object.entries(definition.translations).map(([lang, entry]) => [lang, entry.label]));
    const value = definition.unit ? `${fields[key]} ${definition.unit}` : fields[key];
    return [`<li><span>${escape(roleText({labels}))}</span> <strong>${escape(value)}</strong></li>`];
  });
  return (person?.club ? `<p class="summary-club">${escape(person.club)}</p>` : '')
    + (stats.length ? `<ul class="summary-fields">${stats.join('')}</ul>` : '');
}

export function participantPair(people, profile) {
  return `<div class="summary-pair">${people.map(person => `<div>
    ${person.role ? `<p class="side">${escape(roleText(person.role))}</p>` : ''}
    <strong class="summary-name">${escape(person.name || t('Noch offen'))}</strong>
    ${participantDetails(person, profile)}
    ${person.score != null ? `<p class="summary-score">${escape(t('Score'))} ${escape(person.score)}</p>` : ''}
  </div>`).join('')}</div>`;
}

export function plannedPair(match) {
  return [1, 2].map(slot => match[`participant_${slot}`] ?? {name: match[`placeholder_${slot}`]});
}
