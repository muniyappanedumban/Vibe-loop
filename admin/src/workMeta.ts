// UX 49 + 59: the same facts on every staff work queue: age, priority, owner, due date (and a triage state for feedback). Pure; test/uxLane5.test.ts.
// The server keeps them (GET/PUT /admin/work-meta/{queue}); the age comes from the queue's own time.
export type Meta = { priority?: 'urgent' | 'high' | 'normal' | 'low'; owner?: string; dueAt?: number; state?: string; by?: string; at?: number };
export const PRIORITY: [NonNullable<Meta['priority']>, string][] = [['urgent', 'Urgent'], ['high', 'High'], ['normal', 'Normal'], ['low', 'Low']];
export const STATE: [string, string][] = [['new', 'New'], ['looking', 'Looking at it'], ['planned', 'Planned'], ['fixed', 'Fixed'], ['wont_fix', 'Not doing']];
const span = (ms: number) => { const m = Math.round(Math.abs(ms) / 60_000); return m < 60 ? `${Math.max(1, m)} min` : m < 48 * 60 ? `${Math.round(m / 60)} h` : `${Math.round(m / 1440)} days`; };
/** How long an item has waited: "40 min", "5 h", "3 days". */
export const ageText = (at: number | null | undefined, now: number): string => (at ? (now - at < 60_000 ? 'just now' : span(now - at)) : '—');
/** The due line: "due in 5 h" or "late by 2 days". */
export function dueLine(dueAt: number | null | undefined, now: number): { text: string; late: boolean } {
  if (!dueAt) return { text: '', late: false };
  return now > dueAt ? { text: `late by ${span(now - dueAt)}`, late: true } : { text: `due in ${span(dueAt - now)}`, late: false };
}
/** A date picked in the admin (India day) is due at the end of that day. */
export const dueFromDay = (day: string): number | null => (/^\d{4}-\d{2}-\d{2}$/.test(day) ? Date.parse(`${day}T23:59:00+05:30`) : null);
export const dayOf = (ms: number | null | undefined): string => (ms ? new Date(ms + 5.5 * 3_600_000).toISOString().slice(0, 10) : '');
const RANK: Record<string, number> = { urgent: 0, high: 1, normal: 2, low: 3 };
/** What staff marked urgent or due comes first; everything else keeps the order the page gives it. */
export function urgentFirst<T>(items: T[], meta: (t: T) => Meta | undefined): T[] {
  const key = items.map(t => { const m = meta(t) ?? {}; return [RANK[m.priority ?? 'normal'], m.dueAt ?? Number.MAX_SAFE_INTEGER] as const; });
  return items.map((_, i) => i).sort((a, b) => key[a][0] - key[b][0] || key[a][1] - key[b][1] || a - b).map(i => items[i]);
}
/** The words of the line under an item: what is known, in the order people ask for it. The waiting time only for an item that still waits. */
export function lineParts(m: Meta, at: number | null | undefined, now: number): { wait: string; priority: string; tone: string; owner: string; due: string; late: boolean } {
  const p = PRIORITY.find(([k]) => k === m.priority && k !== 'normal'), d = dueLine(m.dueAt, now);
  return { wait: at ? (now - at < 60_000 ? 'Just came in' : `Waiting ${ageText(at, now)}`) : '', priority: p?.[1] ?? '', tone: m.priority === 'urgent' ? 'red' : m.priority === 'high' ? 'amber' : 'gray', owner: m.owner ? `${m.owner} has it` : '', due: d.text, late: d.late };
}
/** Most urgent first: priority, then late or soonest due, then the oldest. */
export function byUrgency<T>(items: T[], meta: (t: T) => Meta | undefined, at: (t: T) => number | undefined): T[] {
  const key = (t: T) => { const m = meta(t) ?? {}; return [RANK[m.priority ?? 'normal'], m.dueAt ?? Infinity, at(t) ?? Infinity] as const; };
  return [...items].sort((a, b) => { const x = key(a), y = key(b); return x[0] - y[0] || x[1] - y[1] || x[2] - y[2]; });
}
