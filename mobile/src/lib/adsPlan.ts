// Ads Manager by plan (owner 17 Dec, features.adsManagerPlan, OFF): what the server says, and which words fit. Pure (test/adsPlan.test.ts).
export type AdsOffer = { id: string; name: string; perks: string[]; period: string; price: { amount: number; display: string; gstIncluded?: number; gstPercent?: number } };
export type AdsPlan = { on: boolean; open: boolean; why: 'off' | 'before' | 'plan' | 'free'; until: number | null; owner: boolean; plans: AdsOffer[]; replaces: string | null; waiting: { orderId: string; payUrl: string | null } | null; pausedAds: number };

/** What the page shows. Unknown (still loading, or no answer) never closes a tool: the server refuses by itself. */
export type Look = 'open' | 'ask' | 'waiting' | 'team' | 'done';
export const lookOf = (p: AdsPlan | null, wasClosed: boolean): Look => {
  if (!p || !p.on) return 'open';
  if (p.open) return wasClosed ? 'done' : 'open';
  return !p.owner ? 'team' : p.waiting?.payUrl ? 'waiting' : 'ask';
};
export const closed = (p: AdsPlan | null): boolean => !!p && p.on && !p.open;
