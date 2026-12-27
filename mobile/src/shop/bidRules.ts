// Live bids (shopBids, OFF): what a person is told at each moment. Tested in test/bidRules.test.ts; server: backend/app/shop_bids.py.
export type Bid = { open: boolean; now: number; state?: 'open' | 'won' | 'sold' | 'unsold' | 'unpaid' | 'stopped'; from: number; until: number; start: number; step: number; price: number | null; next: number; people: number; mine: 'first' | 'out' | 'none'; most: number | null; payBy: number | null; seller: boolean; moreS: number; again: number };
export type BidRow = Bid & { id: string; name: string; picture: string | null; store: string };
export type BidSay = 'soon' | 'first' | 'out' | 'join' | 'yours' | 'other' | 'sold' | 'mine' | 'none' | 'over';
export function bidSay(b: Bid, now: number): BidSay {
  if (b.state === 'open') return now < b.from ? 'soon' : now >= b.until ? 'over' : b.mine === 'first' ? 'first' : b.mine === 'out' ? 'out' : 'join';
  if (b.state === 'won') return b.mine === 'first' ? 'yours' : 'other'; if (b.state === 'sold') return b.mine === 'first' ? 'mine' : 'sold'; return b.state === 'unsold' ? 'none' : 'over';
}
/** The usual price and the buy buttons make room while the thing is kept for the bidding. */
export const keepsBuy = (b: Bid | null, now: number): boolean => !!b?.open && ((b.state === 'open' && now >= b.from) || (b.state === 'won' && b.mine !== 'first'));
/** Rupees as typed, in paise: whole rupees, at least the next bid; null when it can't be sent. */
export const limitOf = (text: string, least: number): number | null => { const n = Number(text.replace(/[,\s₹]/g, '')); return Number.isInteger(n) && n * 100 >= least && n <= 10_000_000 ? n * 100 : null; };
export const partLeft = (b: Bid, now: number): number => Math.max(0, Math.min(1, (b.until - now) / Math.max(1, b.until - b.from)));
export const clockLeft = (ms: number): string => { const s = Math.max(0, Math.ceil(ms / 1000)), h = Math.floor(s / 3600), m = Math.floor((s % 3600) / 60), two = (n: number) => String(n).padStart(2, '0'); return h ? `${h}:${two(m)}:${two(s % 60)}` : `${m}:${two(s % 60)}`; };
