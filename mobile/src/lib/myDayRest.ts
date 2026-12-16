/** My Day: sleep, calendar and quick actions, the plain rules (test/myDayRest.test.ts). */
export type Sleep = { from: string; to: string };
/** Minutes between going to bed and waking, over midnight too. */
export function sleptMinutes(s: Sleep): number { const at = (t: string) => { const [h, m] = t.split(':').map(Number); return h * 60 + m; }; return (at(s.to) - at(s.from) + 1440) % 1440; }
/** The mean of the nights that were noted; null when there is none. */
export function meanSleep(nights: (Sleep | null | undefined)[]): number | null { const n = nights.filter(Boolean) as Sleep[]; return n.length ? Math.round(n.reduce((a, s) => a + sleptMinutes(s), 0) / n.length) : null; }

/** A month as weeks of seven, Monday first; null = not in this month. */
export function monthGrid(y: number, m: number): (number | null)[][] {
  const lead = (new Date(y, m, 1).getDay() + 6) % 7, days = new Date(y, m + 1, 0).getDate(), cells: (number | null)[] = [...Array(lead).fill(null), ...Array.from({ length: days }, (_, i) => i + 1)];
  while (cells.length % 7) cells.push(null);
  return Array.from({ length: cells.length / 7 }, (_, i) => cells.slice(i * 7, i * 7 + 7));
}
const leap = (y: number) => (y % 4 === 0 && y % 100 !== 0) || y % 400 === 0;
export const SAKA = ['Chaitra', 'Vaisakha', 'Jyaistha', 'Asadha', 'Sravana', 'Bhadra', 'Asvina', 'Kartika', 'Agrahayana', 'Pausa', 'Magha', 'Phalguna'];
/** The Indian national calendar (Saka era), fixed by rule: it starts on 22 March, 21 March in a leap year. The same date all over India. */
export function sakaOf(y: number, m: number, d: number): { day: number; month: number; year: number } {
  const days = (a: number, b: number, c: number) => Math.round(Date.UTC(a, b, c) / 86_400_000);
  const start = (gy: number) => days(gy, 2, leap(gy) ? 21 : 22), now = days(y, m, d), g = now >= start(y) ? y : y - 1;
  let n = now - start(g); const len = [leap(g) ? 31 : 30, 31, 31, 31, 31, 31, 30, 30, 30, 30, 30, 30]; let i = 0;
  while (n >= len[i]) n -= len[i++];
  return { day: n + 1, month: i, year: g - 78 };
}
/** Day of the month in India for a moment. */
export const indiaDay = (ms: number): { y: number; m: number; d: number } => { const t = new Date(ms + 19_800_000); return { y: t.getUTCFullYear(), m: t.getUTCMonth(), d: t.getUTCDate() }; };

export type OwnDate = { id: string; name: string; date: string; yearly: boolean };
/** Own dates on a day; a yearly one comes back on the same day and month (29 February: 28 in other years). */
export function datesOn(all: OwnDate[], day: string): OwnDate[] {
  const [y, md] = [Number(day.slice(0, 4)), day.slice(5)];
  return all.filter(x => x.date === day || (x.yearly && x.date < day && (x.date.slice(5) === md || (x.date.endsWith('02-29') && md === '02-28' && !leap(y)))));
}

/** What the phone opens itself. Android: an intent; iPhone: only what it allows. */
export type Quick = { id: string; android: { action: string; category?: string; data?: string }; ios?: string };
const MAIN = 'android.intent.action.MAIN', CAT = 'android.intent.category.';
export const QUICK: Quick[] = [
  { id: 'music', android: { action: MAIN, category: CAT + 'APP_MUSIC' }, ios: 'music://' },
  { id: 'calendar', android: { action: MAIN, category: CAT + 'APP_CALENDAR' }, ios: 'calshow://' },
  { id: 'maps', android: { action: MAIN, category: CAT + 'APP_MAPS' }, ios: 'maps://' },
  { id: 'browser', android: { action: MAIN, category: CAT + 'APP_BROWSER' } },
  { id: 'phone', android: { action: 'android.intent.action.DIAL' } },
  { id: 'camera', android: { action: 'android.media.action.STILL_IMAGE_CAMERA' } },
  { id: 'sound', android: { action: 'android.settings.SOUND_SETTINGS' } },
  { id: 'quiet', android: { action: 'android.settings.ZEN_MODE_SETTINGS' } },
];

export const TAMIL = ['Chithirai', 'Vaikasi', 'Aani', 'Aadi', 'Aavani', 'Purattasi', 'Aippasi', 'Karthigai', 'Margazhi', 'Thai', 'Maasi', 'Panguni'];
/** Lahiri ayanamsa in degrees at a moment (linear, good to well under a day for these years). */
const ayanamsa = (ms: number) => 23.85306 + ((ms - 946_728_000_000) / 31_557_600_000) * 50.2788 / 3600;
/** Tamil solar date, Thirukanitha (worked out from the sun, as the owner chose first). `sunLon` gives the sun's tropical longitude in
 * degrees at a moment (astronomy-engine on the phone). The month is the sun's sidereal sign at sunset, taken as 6 PM in India: a month
 * that starts before sunset starts that day, after sunset the next day. Places in India can differ by a day; Vakya can differ too. */
export function tamilOf(y: number, m: number, d: number, sunLon: (ms: number) => number): { day: number; month: number } {
  const sign = (k: number) => { const ms = Date.UTC(y, m, d - k, 12, 30); return Math.floor((((sunLon(ms) - ayanamsa(ms)) % 360) + 360) % 360 / 30); };
  const month = sign(0); let k = 1; while (k < 33 && sign(k) === month) k++;
  return { day: k, month };
}
