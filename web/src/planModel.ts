// L1044 / L926 Campaign Planner: a month calendar of the business's own campaigns, in India time. Pure; test/planModel.test.ts.
// OFF unless the server says features["adworks.planner"] is exactly true. It only reads GET /business/campaigns: dates are still set and
// changed in the campaign form, so there is one place for every rule (review, budget, wallet).
type F = Record<string, unknown> | null | undefined;
export const plannerOn = (f: F) => f?.['adworks.planner'] === true;
const IST = 5.5 * 3_600_000, DAY = 86_400_000;
/** "2026-12-06" for a moment, in India time. */
export const istDay = (ms: number) => new Date(ms + IST).toISOString().slice(0, 10);
/** The moment an India-time day starts (00:00 IST). */
export const dayStart = (d: string) => Date.parse(d + 'T00:00:00Z') - IST;
export type Month = { y: number; m: number };      // m: 1–12
export const monthOf = (ms: number): Month => { const d = istDay(ms); return { y: +d.slice(0, 4), m: +d.slice(5, 7) }; };
export const shift = ({ y, m }: Month, by: number): Month => { const i = y * 12 + (m - 1) + by; return { y: Math.floor(i / 12), m: (i % 12) + 1 }; };
export const monthName = ({ y, m }: Month) => new Date(Date.UTC(y, m - 1, 1)).toLocaleDateString('en-IN', { month: 'long', year: 'numeric', timeZone: 'UTC' });
const pad = (n: number) => String(n).padStart(2, '0');
/** Weeks (Monday first) covering the month; days outside it are null. */
export function weeks({ y, m }: Month): (string | null)[][] {
  const first = new Date(Date.UTC(y, m - 1, 1)), n = new Date(Date.UTC(y, m, 0)).getUTCDate(), lead = (first.getUTCDay() + 6) % 7;
  const cells: (string | null)[] = [...Array(lead).fill(null), ...Array.from({ length: n }, (_, i) => `${y}-${pad(m)}-${pad(i + 1)}`)];
  while (cells.length % 7) cells.push(null);
  return Array.from({ length: cells.length / 7 }, (_, i) => cells.slice(i * 7, i * 7 + 7));
}
export type Planned = { id: string; name: string; status: string; startAt: number; endAt: number };
/** Campaigns that run for some part of that India-time day (start before the day ends, end after it starts). */
export const runningOn = <T extends Planned>(all: T[], d: string): T[] => {
  const a = dayStart(d), b = a + DAY; return all.filter(c => c.startAt < b && c.endAt > a);
};
/** Campaigns that touch the month at all, soonest first: the list under the calendar (screen readers and phones read this one). */
export const inMonth = <T extends Planned>(all: T[], mo: Month): T[] => {
  const a = dayStart(`${mo.y}-${pad(mo.m)}-01`), nx = shift(mo, 1), b = dayStart(`${nx.y}-${pad(nx.m)}-01`);
  return all.filter(c => c.startAt < b && c.endAt > a).sort((x, z) => x.startAt - z.startAt || x.name.localeCompare(z.name));
};
/** Ended, cancelled and rejected campaigns are left out unless asked for. */
export const SHOWN = ['draft', 'pending', 'changes', 'approved', 'active', 'paused', 'on_hold'];
