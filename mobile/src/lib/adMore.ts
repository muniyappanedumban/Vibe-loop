// The rest of the Ads Manager's campaign page in the app (features.adsSamePages, OFF): the same words and rules as the website's portalModel, deliveryModel and versionDiff. Pure (test/adMore.test.ts).
import { num } from './locale';
export type AdCamp = { id: string; name: string; type: string; objective: string; postId?: string | null; creative?: Record<string, unknown> | null; pricing: string; budget: number; dailyCap?: number | null; startAt: number; endAt: number;
  targeting?: Record<string, unknown> | null; placements?: string[]; status: string; spent?: number; invalid?: { byReason?: Record<string, number> } | null };
export type Earned = { cost: number; sales: number | null; value: number | null; perRupee: number | null; state: 'none' | 'few' | 'known'; note: string };
export type Delivery = { totals: Record<string, number> | null; auctions: number | null; winRate: number | null; tips: string[]; note: string };
export type Seen = { reach: number | string; byAge: Record<string, number | string>; note: string };
export type Appeal = { id: string; kind: string; target: string; status: string; note?: string | null; at: number };
export type Step = { action: string; note: string; by: string; at: number; snapshot: Record<string, unknown> | null };
const DAY = 86_400_000, HOUR = 3_600_000, n = (x: number) => num(x, 3);

export const canEdit = (c: AdCamp) => ['draft', 'changes', 'rejected'].includes(c.status) && c.pricing !== 'fixed';
export const canCopy = (c: AdCamp) => c.pricing !== 'fixed';      // a ready-made package has its own price and days: choose it again
export const daysOf = (c: AdCamp) => Math.max(1, Math.round((c.endAt - c.startAt) / DAY));

export type Edit = { name: string; budget: string; daily: string; days: string };
export const editOf = (c: AdCamp): Edit => ({ name: c.name, budget: String(c.budget / 100), daily: c.dailyCap ? String(c.dailyCap / 100) : '', days: String(daysOf(c)) });
const paise = (t: string) => /^\d{1,8}(\.\d{1,2})?$/.test(t.trim()) ? Math.round(Number(t) * 100) : null;
export const editProblem = (e: Edit): 'name' | 'budget' | 'daily' | 'days' | null => e.name.trim().length < 2 ? 'name' : !paise(e.budget) ? 'budget'
  : e.daily.trim() && (!paise(e.daily) || paise(e.daily)! > paise(e.budget)!) ? 'daily' : !/^\d{1,2}$/.test(e.days.trim()) || Number(e.days) < 1 || Number(e.days) > 90 ? 'days' : null;

/** What is sent back: everything of the campaign stays, only what the person changed is new. A start that has passed moves to an hour from now. The prices of the hours are the server's own note. */
export function bodyOf(c: AdCamp, e: Edit, now: number) {
  const { slotPrices: _server, ...targeting } = (c.targeting ?? {}) as Record<string, unknown>; const start = c.startAt > now ? c.startAt : now + HOUR;
  const same = Number(e.days) === daysOf(c);
  return { name: e.name.trim(), type: c.type, objective: c.objective, postId: c.postId ?? null, creative: c.creative ?? {}, pricing: c.pricing, budget: paise(e.budget)!, dailyCap: e.daily.trim() ? paise(e.daily) : null,
    startAt: start, endAt: start + (same ? c.endAt - c.startAt : Number(e.days) * DAY), targeting, placements: c.placements ?? ['feed'] };
}
export const copyBody = (c: AdCamp, now: number) => bodyOf({ ...c, startAt: 0, endAt: c.endAt - c.startAt }, { ...editOf(c), name: `${c.name.slice(0, 112)} (copy)` }, now);

export const deliveryRows = (d: Delivery): [string, string][] => !d.totals || d.auctions == null ? [] : ([['tried', d.auctions], ['won', d.totals.won], ['outranked', d.totals.outranked], ['paced', d.totals.pacedOut], ['often', d.totals.freqCapped],
  ['low', d.totals.belowFloor], ...(d.totals.cantPay ? [['money', d.totals.cantPay]] : [])] as [string, number][]).map(([k, v]) => [k, n(v ?? 0)]);
export const ageRows = (s: Seen): [string, string][] => Object.entries(s.byAge ?? {}).filter(([k]) => k !== 'unknown').sort(([a], [b]) => a.localeCompare(b)).map(([k, v]) => [k, typeof v === 'number' ? n(v) : String(v)]);
export const refused = (c: AdCamp): [string, string][] => Object.entries(c.invalid?.byReason ?? {}).filter(([, v]) => v > 0).sort((a, b) => b[1] - a[1]).map(([k, v]) => [k, n(v)]);
export const lastAppeal = (all: Appeal[], kind: string, id: string) => all.filter(a => a.kind === kind && a.target === id).sort((a, b) => b.at - a.at)[0] ?? null;

/** Which parts of the settings changed at each step (newest first); null for the first version. */
export const changesOf = (steps: Step[]): (Step & { changed: string[] | null })[] => steps.map((s, i) => { const old = steps[i + 1]?.snapshot, cur = s.snapshot;
  return { ...s, changed: !steps[i + 1] ? null : !old || !cur ? [] : Object.keys(cur).filter(k => k !== 'status' && JSON.stringify(cur[k]) !== JSON.stringify(old[k])) }; });
