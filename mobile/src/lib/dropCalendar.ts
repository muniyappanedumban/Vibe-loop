// L988 Creator Calendar (features.creatorCalendar, OFF): the person's own scheduled Drops (GET /posts/scheduled, routes_schedule)
// shown as a month in India time. Pure: no fetching here, nothing new on the server.
import { date } from './locale';
const IST_MS = (5 * 60 + 30) * 60_000;
export type Day = { key: string; day: number; inMonth: boolean; count: number };

/** "YYYY-MM-DD" of a moment, in India time. */
export const istDay = (ms: number) => new Date(ms + IST_MS).toISOString().slice(0, 10);

/** The month that holds `anchorMs` (India time) as whole weeks, Monday first; each day counts the Drops going live that day. */
export function monthGrid(anchorMs: number, publishTimes: number[]): { title: string; weeks: Day[][] } {
  const a = new Date(anchorMs + IST_MS); const y = a.getUTCFullYear(); const m = a.getUTCMonth();
  const counts = new Map<string, number>();
  for (const t of publishTimes) if (Number.isFinite(t)) { const k = istDay(t); counts.set(k, (counts.get(k) ?? 0) + 1); }
  const first = Date.UTC(y, m, 1); const lead = (new Date(first).getUTCDay() + 6) % 7;      // Monday = 0
  const daysIn = new Date(Date.UTC(y, m + 1, 0)).getUTCDate(); const cells = Math.ceil((lead + daysIn) / 7) * 7;
  const days: Day[] = [];
  for (let i = 0; i < cells; i++) {
    const d = new Date(first + (i - lead) * 86_400_000); const key = d.toISOString().slice(0, 10);
    days.push({ key, day: d.getUTCDate(), inMonth: d.getUTCMonth() === m, count: counts.get(key) ?? 0 });
  }
  const weeks: Day[][] = []; for (let i = 0; i < days.length; i += 7) weeks.push(days.slice(i, i + 7));
  return { title: date(new Date(first), { month: 'long', year: 'numeric', timeZone: 'UTC' }), weeks };
}

/** The anchor of the month before or after (India time), for the arrows. */
export function shiftMonth(anchorMs: number, by: number): number {
  const a = new Date(anchorMs + IST_MS); return Date.UTC(a.getUTCFullYear(), a.getUTCMonth() + by, 1) - IST_MS + 12 * 3600_000;
}
