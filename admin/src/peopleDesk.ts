/** People and money desk: the day ranges offered, and how a count is written. India days, as the server counts them. */
export const RANGES: [string, string][] = [['today', 'Today'], ['yesterday', 'Yesterday'], ['week', 'Last 7 days'], ['month', 'Last 30 days'], ['custom', 'From date to date']];
const add = (day: string, n: number) => { const d = new Date(day + 'T00:00:00Z'); d.setUTCDate(d.getUTCDate() + n); return d.toISOString().slice(0, 10); };
export const indiaDay = (nowMs: number) => new Date(nowMs + 330 * 60_000).toISOString().slice(0, 10);
/** First and last day of a range, or null when the typed dates cannot be used (the server would refuse them). */
export function rangeOf(kind: string, today: string, first = '', last = ''): { first: string; last: string } | null {
  if (kind === 'today') return { first: today, last: today };
  if (kind === 'yesterday') return { first: add(today, -1), last: add(today, -1) };
  if (kind === 'week') return { first: add(today, -6), last: today };
  if (kind === 'month') return { first: add(today, -29), last: today };
  const ok = (s: string) => /^\d{4}-\d{2}-\d{2}$/.test(s) && !Number.isNaN(Date.parse(s + 'T00:00:00Z'));
  if (!ok(first) || !ok(last) || first > last || last > today) return null;
  return (Date.parse(last + 'T00:00:00Z') - Date.parse(first + 'T00:00:00Z')) / 86_400_000 >= 366 ? null : { first, last };
}
export const count = (n: number | null | undefined) => typeof n === 'number' && Number.isFinite(n) ? n.toLocaleString('en-IN') : 'Not counted';
export type Overview = { tooSmall?: boolean; floor?: number; first: string; last: string; state: string | null; accounts: Record<string, number>; active: Record<string, number>; phones: Record<string, number>; payments: Record<string, number>;
  series: { day: string; new: number; active: number }[]; notCounted: Record<string, string>; notes: Record<string, string>; kinds?: Record<string, number>; places?: Record<string, number>; placeUnknown?: number; zones?: { zone: string; name: string; accounts: number }[]; districts?: Record<string, number>; districtUnknown?: number };
export const NOT_COUNTED_NAMES: Record<string, string> = { firstOpens: 'Opened the app but never signed up', storeInstalls: 'Play Store and App Store installs', gender: 'Men and women', websiteVisits: 'Website visits', erased: 'Erased accounts', profit: 'Profit', partsOther: 'Travel guide, VibeMap, Worth it and RAJI users', subZones: 'Sub-zones and areas' };
export type Visits = { first: string; last: string; days: { day: string; landing: number; ads: number }[]; total: { landing: number; ads: number }; pages: { site: string; page: string; opens: number }[]; note: string };
export type Costs = { kinds: Record<string, string>; months: Record<string, Record<string, number>> };
export const rupees = (paise: number) => `₹${(paise / 100).toLocaleString('en-IN', { maximumFractionDigits: 2 })}`;
/** Typed rupees to paise; null when it is not an amount from 0 up with at most two decimals. Empty is zero. */
export function paiseOf(text: string): number | null {
  const t = text.trim().replace(/,/g, ''); if (t === '') return 0;
  if (!/^\d{1,10}(\.\d{1,2})?$/.test(t)) return null;
  return Math.round(Number(t) * 100);
}
export const costTotal = (c: Record<string, number> | undefined) => Object.values(c ?? {}).reduce((a, b) => a + b, 0);
/** Profit of a month: income from the books minus the costs typed in. No costs typed: not known, never "all income is profit". */
export const profitOf = (income: number, c: Record<string, number> | undefined): number | null => c && Object.keys(c).length ? income - costTotal(c) : null;
export const SITE_NAMES: Record<string, string> = { landing: 'Landing website', ads: 'Ads Manager website' };
export type Parts = { tooSmall?: boolean; floor?: number; first: string; last: string; beforeFirst: string; beforeLast: string; rows: { key: string; part: string; what: string; now: number; before: number }[]; notCounted: string };
export const daysIn = (r: { first: string; last: string }) => Math.round((Date.parse(r.last + 'T00:00:00Z') - Date.parse(r.first + 'T00:00:00Z')) / 86_400_000) + 1;
