// What a Hood event form sends, and what is wrong with it. No React here, so it can be tested alone. Same limits as backend/app/hood_plus.py.
export type EventForm = { title: string; day: string; time: string; hours: string; place: string; about: string };
export const EVENT_LIMITS = { title: 100, place: 120, about: 1000 };
const HOUR = 3_600_000, IST = 5.5 * HOUR;
/** "25-12-2026" and "15:30" in India time → milliseconds; null when it isn't a real date and time. */
function istTime(day: string, time: string): number | null {
  const d = /^\s*(\d{1,2})[-/.](\d{1,2})[-/.](\d{4})\s*$/.exec(day), t = /^\s*(\d{1,2}):(\d{2})\s*$/.exec(time);
  if (!d || !t || +t[1] > 23 || +t[2] > 59) return null;
  const at = Date.UTC(+d[3], +d[2] - 1, +d[1], +t[1], +t[2]), x = new Date(at);
  return x.getUTCDate() === +d[1] && x.getUTCMonth() === +d[2] - 1 ? at - IST : null;
}
export function eventBody(f: EventForm, now: number): 'title' | 'time' | 'hours' | { title: string; at: number; endAt?: number; place?: string; about: string } {
  const title = f.title.trim(), at = istTime(f.day, f.time), h = f.hours.trim(), n = Number(h);
  if (title.length < 3) return 'title';
  if (!at || at <= now || at >= now + 365 * 24 * HOUR) return 'time';
  if (h && !(Number.isInteger(n) && n >= 1 && n <= 168)) return 'hours';
  return { title, at, ...(h ? { endAt: at + n * HOUR } : {}), ...(f.place.trim() ? { place: f.place.trim() } : {}), about: f.about.trim() };
}
