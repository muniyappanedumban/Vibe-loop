// Which pages wait for an Ads Manager plan. The server refuses by itself (402 ads_plan); this only shows the plan page before the work, not after it. Pure.
export type AdsPlan = { on: boolean; open: boolean; why: string; until: number | null; owner: boolean; replaces: string | null; waiting: { orderId: string; payUrl: string | null; phase?: string; title?: string; say?: string; canCancel?: boolean } | null; pausedAds: number;
  plans: { id: string; name: string; perks: string[]; period: string; price: { amount: number; display: string; gstIncluded?: number; gstPercent?: number }; moreSeats?: unknown }[] };
const TOOLS = ['create', 'compose', 'easy', 'offer', 'ad-pictures', 'festivals', 'ab-tests'];
export function needsPlan(p: AdsPlan | null | undefined, seg: string[]): boolean {
  if (!p || !p.on || p.open) return false;
  return TOOLS.includes(seg[0] ?? '') || (seg[0] === 'campaigns' && (seg[1] === 'new' || ['edit', 'duplicate', 'groups'].includes(seg[2] ?? '')));
}
export const sayOpen = (p: AdsPlan): string => p.until ? `Open until ${new Date(p.until).toLocaleDateString('en-IN', { day: 'numeric', month: 'short', year: 'numeric', timeZone: 'Asia/Kolkata' })}, here and in the app.` : 'Open, here and in the app.';
