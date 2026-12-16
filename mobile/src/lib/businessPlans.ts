// Message plans and the week of a business: what the server sends, and the small sums of the page.
export type Plan = { id: string; name: string; text: string; list: string; at: number | null; state: 'draft' | 'asked' | 'yes' | 'sending' | 'sent' | 'stopped' | 'refused'; why: string | null; sent: number | string | null; left: number | string; sentAt?: number | null; seen: string; who: { total: number; now: number | string; no: number | string; week: number | string; later: number | string } | null; mayYes: boolean; waitsFor: 'team' | 'staff' | null };
export type Plans = { business: string; lists: { id: string; name: string; people: number }[]; items: Plan[]; rules: { perWeek: number; perWeekAll: number; quietFrom: number; quietTo: number } };
export type Item = { kind: 'post' | 'ad' | 'message' | 'banner'; id: string; title: string; at: number; until: number | null; state: string; waits: 'LoopVib' | 'second' | 'you' | null; route: string; params: Record<string, unknown> };
export type Week = { from: number; until: number; items: Item[]; festivals: { name: string; at: number }[] };
export type Check = { items: { key: 'words' | 'picture' | 'link'; level: 'ok' | 'look' | 'stop'; say: string[] }[]; note: string };
const DAY = 86_400_000, HALF = 1_800_000;

/** A new plan's own id; the same press twice is one plan. */
export const newId = (now = Date.now(), r = Math.random()): string => `p${now.toString(36)}${Math.floor(r * 46_656).toString(36).padStart(3, '0')}`;
export const nextHalf = (now: number): number => Math.ceil((now + HALF) / HALF) * HALF;
/** Seven days from Monday. Something that runs for days stands on its first day of this week. */
export function dayKeys(w: Week): { at: number; items: Item[]; festivals: Week['festivals'] }[] {
  const of = (at: number) => Math.min(6, Math.max(0, Math.floor((at - w.from) / DAY)));
  return [0, 1, 2, 3, 4, 5, 6].map(n => ({ at: w.from + n * DAY, items: w.items.filter(i => of(i.at) === n), festivals: w.festivals.filter(f => of(f.at) === n) }));
}
export const waitsWord = (w: Item['waits'], say: { you: string; second: string; staff: string }): string => w === 'you' ? say.you : w === 'second' ? say.second : w === 'LoopVib' ? say.staff : '';
