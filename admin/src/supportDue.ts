/** Support desk (R67 rows 61, 62): the due line of a ticket from the server's timers, and one age rule in plain words. No screen code. */
export type Sla = { ackDueAt: number; ackAt: number | null; resolveDueAt: number; resolvedAt: number | null; ackOverdue: boolean; resolveOverdue: boolean; windowHours: number };
export type Due = { text: string; late: boolean };
const span = (ms: number) => { const m = Math.round(Math.abs(ms) / 60_000); if (m < 60) return `${Math.max(1, m)} min`; const h = Math.max(1, Math.round(Math.abs(ms) / 3_600_000)); return h < 48 ? `${h} h` : `${Math.round(h / 24)} days`; };

/** What staff need next: the first answer if none was given yet, otherwise the fix. */
export function due(s: Sla | null | undefined, now: number): Due {
  if (!s) return { text: '', late: false };
  if (s.resolvedAt) return { text: s.resolveOverdue ? 'Resolved late' : 'Resolved in time', late: false };
  if (!s.ackAt) return now > s.ackDueAt ? { text: `First answer late by ${span(now - s.ackDueAt)}`, late: true } : { text: `First answer due in ${span(s.ackDueAt - now)}`, late: false };
  return now > s.resolveDueAt ? { text: `Fix late by ${span(now - s.resolveDueAt)}`, late: true } : { text: `Fix due in ${span(s.resolveDueAt - now)}`, late: false };
}

export type AgeRule = { id: string; when: 'unanswered' | 'waiting'; afterHours: number; do: 'raise' | 'escalate' | 'close'; on: boolean };
export const STEPS: Record<AgeRule['when'], AgeRule['do'][]> = { unanswered: ['raise', 'escalate'], waiting: ['close'] };
export const WHEN_WORDS: Record<AgeRule['when'], string> = { unanswered: 'No staff answer yet', waiting: 'We asked the person and they did not answer' };
export const DO_WORDS: Record<AgeRule['do'], string> = { raise: 'Raise the priority one step', escalate: 'Escalate the ticket', close: 'Close it and tell the person' };
export const ruleLine = (r: AgeRule) => `${WHEN_WORDS[r.when]} for ${r.afterHours} h → ${DO_WORDS[r.do].toLowerCase()}`;
/** Why the list cannot be saved, or null. The server checks the same things. */
export function rulesProblem(rs: AgeRule[]): string | null {
  if (rs.length > 10) return 'Up to 10 rules.';
  const ids = new Set<string>();
  for (const r of rs) {
    if (!/^[a-z0-9_-]{1,24}$/.test(r.id) || ids.has(r.id)) return 'Each rule needs its own short name (a-z, 0-9, - or _).';
    ids.add(r.id);
    if (!Number.isInteger(r.afterHours) || r.afterHours < 1 || r.afterHours > 720) return `Rule ${r.id}: hours must be 1 to 720.`;
    if (!STEPS[r.when].includes(r.do)) return `Rule ${r.id}: that step is not possible for that kind of wait.`;
  }
  return null;
}
