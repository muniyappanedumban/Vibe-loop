// R53 approved screen "campaign analytics" (R62): one campaign's paid results per time window. Server: GET
// /business/campaigns/{id}/report?window=1h|24h|7d|all (vibeloop5), same report plus {window, frequency, cpm, cpc, videoViews, from, to};
// cpm / cpc in paise; reach is distinct viewers and may be hidden (null) under the small-group rule. Pure, tested.
export const WINDOWS = [['1h', 'Last hour'], ['24h', '24 hours'], ['7d', '7 days'], ['all', 'Lifetime']] as const;
export type Win = typeof WINDOWS[number][0];
export type WinReport = { reachNote?: string; window?: string; reach?: number | null; impressions?: number; clicks?: number; videoViews?: number | null; frequency?: number | null; cpm?: number | null; cpc?: number | null; from?: number; to?: number };
/** A server without windows ignores the parameter: no `window` in the answer means don't show the window view at all. */
export const hasWindows = (r: WinReport | null | undefined) => !!r && typeof r.window === 'string';
const n = (v: number | null | undefined) => (v == null ? '—' : v.toLocaleString('en-IN'));
const inr = (p: number | null | undefined) => (p == null ? '—' : `₹${(p / 100).toLocaleString('en-IN', { minimumFractionDigits: p % 100 ? 2 : 0, maximumFractionDigits: 2 })}`);
/** The tiles in order; never invents a number: missing → "—", hidden reach says why. */
export function winTiles(r: WinReport): { label: string; value: string; note?: string }[] {
  return [
    { label: 'Paid reach', value: n(r.reach), note: r.reach == null ? 'Hidden while too few people to show safely' : undefined },
    { label: 'Impressions', value: n(r.impressions) },
    { label: 'Frequency', value: r.frequency == null ? '—' : r.frequency.toFixed(1) },
    { label: 'Clicks', value: n(r.clicks) },
    { label: 'Video views', value: n(r.videoViews) },
    { label: 'Cost of 1,000 views', value: inr(r.cpm) },
    { label: 'Cost of one click', value: inr(r.cpc) },
  ];
}
