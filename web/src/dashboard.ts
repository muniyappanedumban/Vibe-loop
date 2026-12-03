// R113 batch 2: pure helpers for the dashboard (pacing, per-day sums, the line chart), the campaign table's bulk actions and
// inline budget, and the creative drop zone. Tested in test/dashboard.test.ts. Every number comes from a server response.

type Pace = { budget: number; spent: number; startAt: number; endAt: number; dailyCap: number | null };
/** Spend vs budget, and how much of the schedule has passed (both 0–100, rounded). `ahead`/`behind` only when 10 points apart. */
export function pacing(c: Pace, now: number) {
  const spentPct = c.budget > 0 ? Math.min(100, Math.max(0, Math.round(c.spent / c.budget * 100))) : 0;
  const span = c.endAt - c.startAt;
  const timePct = span > 0 ? Math.min(100, Math.max(0, Math.round((now - c.startAt) / span * 100))) : 0;
  const state: 'ahead' | 'behind' | 'on' = spentPct - timePct > 10 ? 'ahead' : timePct - spentPct > 10 ? 'behind' : 'on';
  return { spentPct, timePct, state };
}

export type Day = { day: string; impressions: number; clicks: number; spend: number };
/** Adds several campaigns' per-day rows into one row per day, oldest first. */
export function sumByDay(lists: readonly (readonly Day[])[]): Day[] {
  const m = new Map<string, Day>();
  for (const l of lists) for (const r of l) {
    const x = m.get(r.day) ?? { day: r.day, impressions: 0, clicks: 0, spend: 0 };
    x.impressions += r.impressions || 0; x.clicks += r.clicks || 0; x.spend += r.spend || 0; m.set(r.day, x);
  }
  return [...m.values()].sort((a, b) => a.day.localeCompare(b.day));
}
/** Today's date in IST as YYYY-MM-DD (the server's day keys are IST days). */
export const istDay = (ms: number) => new Date(ms + 5.5 * 3600_000).toISOString().slice(0, 10);
export type Range = '7' | '30' | 'all';
/** The rows in the last 7 or 30 IST days (today included), or all of them. */
export function inRange(days: readonly Day[], range: Range, now: number): Day[] {
  if (range === 'all') return [...days];
  const from = istDay(now - (Number(range) - 1) * 864e5);
  return days.filter(d => d.day >= from);
}
export function totals(days: readonly Day[]) {
  return days.reduce((t, d) => ({ impressions: t.impressions + d.impressions, clicks: t.clicks + d.clicks, spend: t.spend + d.spend }), { impressions: 0, clicks: 0, spend: 0 });
}
/** The SVG polyline for one series in a w×h box (with a 4px inset). One point draws a short flat line so it stays visible. */
export function linePath(vals: readonly number[], w: number, h: number) {
  const max = Math.max(1, ...vals), n = vals.length, pad = 4;
  const pts = vals.map((v, i) => ({ x: n === 1 ? w / 2 : pad + i * (w - 2 * pad) / (n - 1), y: h - pad - (v / max) * (h - 2 * pad) }));
  const r = (x: number) => Math.round(x * 10) / 10;
  const d = !pts.length ? '' : n === 1 ? `M${r(pts[0].x - 6)} ${r(pts[0].y)}H${r(pts[0].x + 6)}` : pts.map((p, i) => `${i ? 'L' : 'M'}${r(p.x)} ${r(p.y)}`).join('');
  return { d, pts, max };
}

/** What the bulk bar may do with a campaign — only what the server allows for that status (routes_advertisers.business_action, ads_goals.archive). */
export type Bulk = 'pause' | 'resume' | 'archive';
export function bulkAllowed(action: Bulk, status: string, canArchive: (s: string) => boolean) {   // canArchive: goals.ts (kept outside so this module has no imports)
  return action === 'pause' ? status === 'approved' || status === 'active' : action === 'resume' ? status === 'paused' : canArchive(status);
}
/** The server lets a campaign's settings change only while it's a draft or sent back (PUT /business/campaigns/{id}); it returns as a draft. */
export const canEditBudget = (status: string) => ['draft', 'changes', 'rejected'].includes(status);
/** The inline budget's problem, or null. Rupees in; the server's minimum and the daily cap (paise) apply, as validate_campaign. */
export function budgetProblem(text: string, minBudget: number | undefined, dailyCap: number | null): string | null {
  const v = Number(text);
  if (!text.trim() || !Number.isFinite(v) || v <= 0) return 'Enter a budget in rupees';
  const p = Math.round(v * 100);
  if (minBudget && p < minBudget) return `Minimum budget is ₹${minBudget / 100}`;
  if (dailyCap != null && dailyCap > p) return 'Daily cap can’t exceed the budget';
  return null;
}
type Full = { name: string; type: string; objective: string; postId: string | null; creative: Record<string, unknown>; pricing: string; budget: number; dailyCap: number | null;
  startAt: number; endAt: number; targeting: Record<string, unknown>; placements: string[] };
/** The PUT body: the campaign exactly as the server sent it, with only the budget changed. */
export const withBudget = (c: Full, budget: number) => ({ name: c.name, type: c.type, objective: c.objective, postId: c.postId, creative: c.creative, pricing: c.pricing,
  budget, dailyCap: c.dailyCap, startAt: c.startAt, endAt: c.endAt, targeting: c.targeting, placements: c.placements });

/** Whether a dropped file matches an <input accept> list (MIME types or type/*), as the file picker would filter it. */
export function accepts(accept: string, file: { type: string }) {
  const t = (file.type || '').toLowerCase();
  return !!t && accept.split(',').map(s => s.trim().toLowerCase()).some(a => a === t || (a.endsWith('/*') && t.startsWith(a.slice(0, -1))));
}

/** Null numbers mean hidden only for a campaign that may have run. What it spent can't tell alone: one paid by click has views before it costs anything (vibeloop4). */
export const mayHaveRun = (c: { status: string; spent: number }) => c.spent > 0 || ['active', 'paused', 'completed', 'cancelled', 'archived'].includes(c.status);
/** Impressions and clicks over several campaigns. The server sends null where too few people saw one; those are left out and, if the campaign may have run, counted in `hidden`. Only hidden ones: null. */
export function delivered(cs: readonly { impressions: number | null; clicks: number | null; spent: number; status: string }[]) {
  const shown = cs.filter(c => c.impressions != null), hidden = cs.filter(c => c.impressions == null && mayHaveRun(c)).length, none = !shown.length && hidden > 0;
  const add = (k: 'impressions' | 'clicks') => none ? null : shown.reduce((s, c) => s + (c[k] ?? 0), 0);
  const impressions = add('impressions'), clicks = add('clicks');
  return { impressions, clicks, ctr: impressions && clicks != null ? `${(clicks / impressions * 100).toFixed(2)}%` : null, hidden };
}
export const hiddenNote = (n: number) => n ? `${n} ${n === 1 ? 'campaign' : 'campaigns'} seen by too few people ${n === 1 ? 'isn’t' : 'aren’t'} counted` : '';
