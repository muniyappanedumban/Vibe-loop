// My Day: the person's own health notes, kept on this phone only. Plain rules here (node tests); the phone side is myDayStore.ts.
/** What one entry can be. `value` is each part's own shape; the part's lane owns it. */
export type MyDayKind = 'steps' | 'route' | 'workout' | 'yoga' | 'activity' | 'meal' | 'water' | 'weight' | 'sleep' | 'habit' | 'vibe' | 'medicine' | 'focus' | 'plan' | 'chat' | 'care' | 'note';
export type MyDayEntry<T = any> = { id: string; kind: MyDayKind; at: number; value: T };
/** Lists that belong to no single day. */
export type MyDayList = 'reminders' | 'medicines' | 'favourites' | 'shopping' | 'habits' | 'goals' | 'activities' | 'choices' | 'dates' | 'routines' | 'friend' | 'jars' | 'brief' | 'gratitude' | 'study' | 'budget' | 'weekend' | 'commute' | 'times' | 'formfill';

/** The person's own calendar day, yyyy-mm-dd, by the phone's clock (not UTC: a walk at 1 in the morning belongs to that night's date). */
export function dayOf(t: number | Date = Date.now()): string {
  const d = new Date(t), p = (n: number) => String(n).padStart(2, '0');
  return `${d.getFullYear()}-${p(d.getMonth() + 1)}-${p(d.getDate())}`;
}
export const isDay = (s: string) => /^\d{4}-\d{2}-\d{2}$/.test(s) && dayOf(new Date(+s.slice(0, 4), +s.slice(5, 7) - 1, +s.slice(8), 12)) === s;
/** `n` days up to and including `last`, oldest first. Noon is used so that a change of clock never skips or repeats a day. */
export function daysUpTo(last: string, n: number): string[] {
  const [y, m, d] = last.split('-').map(Number);
  return Array.from({ length: n }, (_, i) => dayOf(new Date(y, m - 1, d - (n - 1 - i), 12)));
}
/** The same id replaces (steps and water of a day are one entry that grows); a new id is added. Always in time order. */
export function putEntry(list: MyDayEntry[], e: MyDayEntry): MyDayEntry[] {
  return [...list.filter(x => x.id !== e.id), e].sort((a, b) => a.at - b.at);
}
/** Stored text back to a list; anything that isn't one is an empty day, never a crash. */
export function parseDay(text: string | null): MyDayEntry[] {
  try { const l = JSON.parse(text ?? '[]'); return Array.isArray(l) ? l.filter(e => e && typeof e.id === 'string' && typeof e.kind === 'string') : []; } catch { return []; }
}
export const rootOf = (uid: string) => `vl-myday:${uid}:`;

/** Accounts waiting to be erased: who is signed in here again (stays), and whose date is over (their notes go). */
export function leavers(dates: Record<string, number>, here: string[], now: number): { back: string[]; gone: string[] } {
  const ids = Object.keys(dates); return { back: ids.filter(i => here.includes(i)), gone: ids.filter(i => !here.includes(i) && dates[i] <= now) };
}
