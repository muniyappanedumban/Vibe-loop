/** A creator's costs, shop links, sessions and shared sales: what the server would refuse is said first. Amounts are paise (test/creatorMoney.test.ts). */
import { paiseOf, rupees } from './earnTools';
import { parseWhen } from './whenField';
import { date, dateTime } from './locale';
export type Said<T> = { ok: true; body: T } | { ok: false; say: string };
const no = (say: string) => ({ ok: false as const, say });
export type Cost = { month: string; amount: number; note: string; at: number };
export type Month = { month: string; revenue: number; costs: number; net: number; fee: number; items: Cost[] };
export type Forecast = { history: { month: string; amount: number }[]; next: { month: string; estimate: number; low: number; high: number } };
export type Fan = { userId: string; handle: string | null; lifetime: number; payments: number; first: number; last: number };
export type ShopLink = { i: number; title: string; url: string; clicks?: number };
export type Slot = { id: string; startAt: number; minutes: number; price: number; title: string; state: 'open' | 'held' | 'booked'; mine?: boolean; bookedBy?: string; bookedName?: string | null };
export type Part = { userId: string; bps: number; accepted: boolean; handle?: string | null };
export type Split = { creator: string; creatorName: string | null; title: string; parts: Part[]; creatorKeepsBps: number };

/** The server counts months in UTC; so does the fees card. */
export const monthNow = (ms = Date.now()): string => new Date(ms).toISOString().slice(0, 7);
export const monthBy = (m: string, d: number): string => { const [y, mo] = m.split('-').map(Number); return new Date(Date.UTC(y, mo - 1 + d, 1)).toISOString().slice(0, 7); };
/** The first year of the Indian financial year (April to March) a moment is in, and how the server names it: 2026-27. */
export const fyNow = (ms = Date.now()): number => { const [y, m] = monthNow(ms).split('-').map(Number); return m >= 4 ? y : y - 1; };
export const fyName = (y: number): string => `${y}-${String(y + 1).slice(2)}`;
export const monthName = (m: string): string => date(new Date(`${m}-15T12:00:00Z`), { month: 'long', year: 'numeric', timeZone: 'UTC' });
export function costReady(month: string, amount: string, note: string): Said<{ month: string; amount: number; note: string }> {
  const a = paiseOf(amount);
  if (a === null || a < 1) return no('Type what it cost in rupees, for example 450');
  return a > 100_000_000 ? no(`At most ${rupees(100_000_000)}`) : { ok: true, body: { month, amount: a, note: note.trim().slice(0, 120) } };
}
export function linkReady(title: string, url: string): Said<{ title: string; url: string }> {
  const t = title.trim(), u = url.trim();
  if (!t || t.length > 60) return no('Give the link a name, 1 to 60 letters');
  return /^https:\/\/[^\s/]+\.[^\s]+$/.test(u) && u.length <= 300 ? { ok: true, body: { title: t, url: u } } : no('The link must start with https://');
}
export function slotReady(title: string, when: string, minutes: string, price: string, now = Date.now()): Said<{ title: string; startAt: number; minutes: number; price: number }> {
  const t = title.trim(), at = parseWhen(when, 18), m = Number(minutes.trim()), p = paiseOf(price);
  if (!t || t.length > 60) return no('Say what the session is, in 1 to 60 letters');
  if (Number.isNaN(at)) return no('Type the day and time like 25-12-2026 18:00');
  if (at < now + 3_600_000) return no('It must start at least 1 hour from now');
  if (!/^\d{1,3}$/.test(minutes.trim()) || m < 15 || m > 180) return no('How long: 15 to 180 minutes');
  return p === null || p < 100 || p > 10_000_000 ? no(`The price can be ${rupees(100)} to ${rupees(10_000_000)}`) : { ok: true, body: { title: t, startAt: at, minutes: m, price: p } };
}
/** A share typed in percent, as the server's hundredths of a percent. */
export function shareReady(text: string, others: Part[]): Said<number> {
  const t = text.trim().replace(/\s*%$/, '');
  if (!/^\d{1,2}(\.\d{1,2})?$/.test(t) || Number(t) < 1 || Number(t) > 90) return no('The share can be 1 to 90 percent');
  const bps = Math.round(Number(t) * 100);
  return others.reduce((a, x) => a + x.bps, bps) > 9000 ? no('You keep at least 10 percent yourself') : { ok: true, body: bps };
}
export const pct = (bps: number): string => `${bps / 100}%`;
/** A time as it is typed. */
export const whenText = (ms: number): string => { const d = new Date(ms), p = (n: number) => String(n).padStart(2, '0'); return `${p(d.getDate())}-${p(d.getMonth() + 1)}-${d.getFullYear()} ${p(d.getHours())}:${p(d.getMinutes())}`; };
export const slotWhen = (s: Pick<Slot, 'startAt' | 'minutes'>): string => `${dateTime(new Date(s.startAt), { day: 'numeric', month: 'short', year: 'numeric', hour: 'numeric', minute: '2-digit', timeZone: 'Asia/Kolkata' })} (India time), ${s.minutes} minutes`;
