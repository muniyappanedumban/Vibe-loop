import { dateTime } from './locale';
/** Bookings at a store (test/shopBook.test.ts; server: backend/app/shop_book.py). Days and times are India's, whatever the phone's own clock zone is. */
const DAY = 86_400_000, IST = 19_800_000;
export const dayOf = (ms: number) => new Date(ms + IST).toISOString().slice(0, 10);
/** The days a person can choose: today and the days after, without the store's closed ones. */
export const daysFrom = (now: number, ahead: number, closed: string[]): string[] => Array.from({ length: Math.min(ahead, 180) + 1 }, (_, i) => dayOf(now + i * DAY)).filter(d => !closed.includes(d));
const say = (ms: number, o: Intl.DateTimeFormatOptions) => dateTime(new Date(ms), { timeZone: 'Asia/Kolkata', ...o });
export const timeOf = (ms: number) => say(ms, { hour: 'numeric', minute: '2-digit' });
export const dayShort = (d: string) => say(Date.parse(`${d}T06:30:00Z`), { weekday: 'short', day: 'numeric', month: 'short' });
/** The parts of a day for a tile. */
export const dayBits = (d: string) => { const at = Date.parse(`${d}T06:30:00Z`); return { week: say(at, { weekday: 'short' }), day: say(at, { day: 'numeric' }), month: say(at, { month: 'short' }) }; };
export const whenOf = (ms: number) => `${dayShort(dayOf(ms))}, ${timeOf(ms)}`;
/** A closed day typed by the store: 2026-12-25, or 25-12-2026 as people write it. */
export const dateIn = (raw: string): string | null => {
  const s = raw.trim(); const m = /^(\d{1,2})[-/.](\d{1,2})[-/.](\d{4})$/.exec(s); const iso = m ? `${m[3]}-${m[2].padStart(2, '0')}-${m[1].padStart(2, '0')}` : s;
  return /^\d{4}-\d{2}-\d{2}$/.test(iso) && !Number.isNaN(Date.parse(iso)) && new Date(iso).toISOString().slice(0, 10) === iso ? iso : null;
};
