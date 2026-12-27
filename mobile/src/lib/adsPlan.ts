// Ads Manager by plan (owner 17 Dec, features.adsManagerPlan, OFF): what the server says, and which words fit. Pure (test/adsPlan.test.ts).
export type AdsOffer = { id: string; name: string; perks: string[]; period: string; price: { amount: number; display: string; gstIncluded?: number; gstPercent?: number }; /** steps for more people (planSeats.ts) */ moreSeats?: unknown };
export type AdsPlan = { on: boolean; open: boolean; why: 'off' | 'before' | 'plan' | 'free'; until: number | null; owner: boolean; plans: AdsOffer[]; replaces: string | null; waiting: { orderId: string; payUrl: string | null; /** what became of it so far (paySay.ts) */ phase?: string; amount?: number; /** it can be stopped, to take another plan */ canCancel?: boolean } | null; pausedAds: number };

/** What the page shows. Unknown (still loading, or no answer) never closes a tool: the server refuses by itself. */
export type Look = 'open' | 'ask' | 'waiting' | 'team' | 'done';
export const lookOf = (p: AdsPlan | null, wasClosed: boolean): Look => {
  if (!p || !p.on) return 'open';
  if (p.open) return wasClosed ? 'done' : 'open';
  return !p.owner ? 'team' : p.waiting ? 'waiting' : 'ask';      // without payUrl: paid to our own UPI ID, or the bank is still being asked
};
export const closed = (p: AdsPlan | null): boolean => !!p && p.on && !p.open;
