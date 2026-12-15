// The Mood viewer's arithmetic: which Moods belong together, what comes next, when one ends.
import { date } from './locale';
type M = { id: string; by: { id: string } | string; at: number; expiresAt: number };
const who = (v: M) => (typeof v.by === 'string' ? v.by : v.by.id);
/** This person's Moods, in the order they play: the oldest first. */
export const together = <T extends M>(all: T[], v: T): T[] => { const l = all.filter(x => who(x) === who(v)); return (l.some(x => x.id === v.id) ? l : [...l, v]).sort((a, b) => a.at - b.at || a.id.localeCompare(b.id)); };
export const step = <T extends M>(all: T[], v: T, by: 1 | -1): T | null => { const l = together(all, v); return l[l.findIndex(x => x.id === v.id) + by] ?? null; };
/** What is left, rounded down, in the biggest unit that isn't zero. */
export const left = (end: number, now: number): { n: number; unit: 'hours' | 'minutes' } | null => {
  const min = Math.floor((end - now) / 60_000); return end <= now ? null : min >= 60 ? { n: Math.floor(min / 60), unit: 'hours' } : { n: Math.max(1, min), unit: 'minutes' };
};
export const dayOf = (at: number, now: number): 'today' | 'yesterday' | 'before' => {
  const d = date(at); return d === date(now) ? 'today' : d === date(now - 86_400_000) ? 'yesterday' : 'before';      // India time, as everywhere in the app
};
/** The ending times a person may pick; what they picked earlier stays in the list while it is allowed. */
export const endChoices = (max: number, now: number): number[] => [...new Set([1, 6, 12, 24, 48, 72, max, now])].filter(h => h > 0 && h <= max).sort((a, b) => b - a);
/** Old Moods by month in India time, in the order they came (newest first). */
export const byMonth = <T extends { at: number }>(all: T[]): { month: string; items: T[] }[] => {
  const out: { month: string; items: T[] }[] = [];
  for (const x of all) { const month = date(x.at, { month: 'long', year: 'numeric' }); const g = out[out.length - 1]; if (g?.month === month) g.items.push(x); else out.push({ month, items: [x] }); }
  return out;
};
