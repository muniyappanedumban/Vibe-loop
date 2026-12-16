// Local guide (owner yes 14 Dec 2026; off): what staff wrote for a state or district, with its source and the day they checked it.
import { rupees } from './tripRoute';

export type Fact = { note?: string; id: string; group: string; title: string; text: string; town: string; low: number | null; high: number | null; unit: string; opens: string | null; closes: string | null; gate: boolean; months: number[];
  url: string; source: string; lat: number | null; lng: number | null; checked: number | null; old?: boolean; wide?: boolean };
export type LocalPage = { state: { code: string; name: string }; district: { id: string; name: string } | null; districts: { id: string; name: string }[]; groups: { key: string; name: string }[]; items: Fact[] };
export type LocalStates = { states: { code: string; name: string; lines: number }[] };

/** "₹20", "₹20 to ₹40", "Free"; nothing when no price was given. */
export const priceLine = (f: Pick<Fact, 'low' | 'high' | 'unit'>) => (f.low == null ? '' : `${f.high != null && f.high > f.low ? `${rupees(f.low)} to ${rupees(f.high)}` : f.low === 0 ? 'Free' : rupees(f.low)}${f.unit ? ` ${f.unit}` : ''}`);
const mins = (s: string) => { const m = /^(\d\d):(\d\d)$/.exec(s); return m ? +m[1] * 60 + +m[2] : NaN; };
export const clock = (s: string) => { const n = mins(s), h = Math.floor(n / 60); return Number.isNaN(n) ? s : `${h % 12 || 12}${n % 60 ? `:${String(n % 60).padStart(2, '0')}` : ''} ${h < 12 ? 'am' : 'pm'}`; };
/** Minutes of the day in India, whatever the phone's own clock zone is. */
export const indiaMinutes = (now: Date) => { const d = new Date(now.getTime() + 330 * 60_000); return d.getUTCHours() * 60 + d.getUTCMinutes(); };
/** A gate with opening and closing times: open now or not, and how many minutes until that changes. Works over midnight too. */
export function gateNow(opens: string, closes: string, at: number): { open: boolean; left: number } | null {
  const o = mins(opens), c = mins(closes); if (Number.isNaN(o) || Number.isNaN(c) || o === c) return null;
  const until = (t: number) => (t - at + 1440) % 1440 || 1440; const open = o < c ? at >= o && at < c : at >= o || at < c; return { open, left: until(open ? c : o) };
}
/** This month's lines first; nothing is hidden for the season, it only moves down. */
export const bySeason = (items: Fact[], month: number) => { const now = (f: Fact) => !f.months?.length || f.months.includes(month); return [...items.filter(now), ...items.filter(f => !now(f))]; };
const M = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'];
export const monthLine = (m: number[]) => (m?.length && m.length < 12 ? m.map(x => M[x - 1]).join(', ') : '');
