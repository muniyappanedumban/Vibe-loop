// R67 part 4: the campaign price estimate (vibeloop5 POST /business/campaigns/quote; nothing stored or charged). Pure, tested.
export type Quote = { ok: boolean; problems: string[]; pricing: string; budget: number; days: number; perDay?: number | null; rate?: { cpm: number } | null;
  estImpressions?: { min: number; max: number } | null; gst?: { applied: boolean; rateBps: number; taxable: number; tax: number };
  lines: { label: string; amount: number }[]; notes: string[]; slab?: { key: string; name: string } | null; fees?: { name: string; percent?: number | null; amount?: number | null }[] };
/** The request, or null while the form can't be priced yet (no budget, or dates missing). Money in paise; dates as ms. */
export function quoteBody(d: { pricing: string; placements: string[] }, budget: number, cap: number | null, start: number | null, end: number | null, targeting?: Record<string, unknown>) {
  if (!Number.isFinite(budget) || budget < 100 || !start || !end) return null;
  return { pricing: d.pricing === 'fixed' ? 'fixed' : 'cpm', budget, ...(cap ? { dailyCap: cap } : {}), startAt: start, endAt: end, placements: d.placements.length ? d.placements : ['feed'], ...(targeting ? { targeting } : {}) };
}
/** "18,000–30,000" people shown, or null when the server gave no estimate. */
export const shownRange = (q: Quote) => q.estImpressions ? `${q.estImpressions.min.toLocaleString('en-IN')}–${q.estImpressions.max.toLocaleString('en-IN')}` : null;
export const feeText = (f: { percent?: number | null; amount?: number | null }) => f.percent != null ? `${f.percent}%` : f.amount != null ? `₹${(f.amount / 100).toLocaleString('en-IN')}` : '—';
