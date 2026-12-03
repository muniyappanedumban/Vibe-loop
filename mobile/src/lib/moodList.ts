/** The moods people can give a Drop: staff edit them (GET /app-config moods, vibeloop5). An older server sends none: the five the app always had. Pure (test/moodList.test.ts). */
export type Mood = { key: string; label: string };
export const FIRST_MOODS: Mood[] = ['Happy', 'Funny', 'Inspiring', 'Relaxing', 'Emotional'].map(k => ({ key: k, label: k }));
const word = (v: unknown) => (typeof v === 'string' ? v.trim() : '');
/** An empty list stays empty: staff turned all moods off, and nothing is offered. */
export function moodList(sent: unknown): Mood[] {
  if (!Array.isArray(sent)) return FIRST_MOODS;
  const out: Mood[] = []; for (const m of sent) { const key = word(m?.key); if (key && !out.some(x => x.key === key)) out.push({ key, label: word(m?.label) || key }); }
  return out;
}
/** What is saved: a mood that is offered, else the first one; none offered: none. */
export const moodFor = (list: readonly Mood[], chosen: string): string => (list.some(m => m.key === chosen) ? chosen : list[0]?.key ?? '');
/** A mood staff took away still says its own name on older Drops. */
export const moodLabel = (list: readonly Mood[], key: string | null | undefined): string => list.find(m => m.key === key)?.label ?? key ?? '';
