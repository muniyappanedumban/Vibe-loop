// R143 price compare + partner reviews (owner 29-30 Nov via R141 audit; server shapes vibeloop8). Partner prices only, never scraped.
import { plural } from './plural';
export type Offer = { partner: { id: string; name: string }; priceMinor: number; currency: string; url: string; inStock: boolean; asOf: number; source: string; sponsored: boolean; affiliate: boolean };
export type Product = { id: string; title: string; brand?: string; category?: string; image?: string; specs?: Record<string, string>; offers: Offer[]; cheapest?: number; note?: string };
export type Review = { id: string; rating: number; text: string; at: number; author: { id: string; handle: string; name: string; hue?: number }; verifiedPurchase: boolean };

export const money = (minor: number, cur = 'INR') => `${cur === 'INR' ? '₹' : cur + ' '}${(minor / 100).toLocaleString('en-IN', { minimumFractionDigits: minor % 100 ? 2 : 0, maximumFractionDigits: 2 })}`;
export function ago(t: number, now = Date.now()): string { const m = Math.max(0, Math.round((now - t) / 60_000)); return m < 1 ? 'just now' : m < 60 ? `${m} min ago` : m < 1440 ? `${Math.round(m / 60)} h ago` : `${Math.round(m / 1440)} d ago`; }
/** Labels the law and the stores need: a paid placement and an earning link are always said, never hidden. */
export function offerTags(o: Offer): string[] { return [o.sponsored ? 'Sponsored' : '', o.affiliate ? 'We may earn from this link' : '', o.inStock ? '' : 'Out of stock'].filter(Boolean); }
/** Cheapest IN-STOCK offer by price (the server's pick is only a hint; a sponsored one never wins on placement). */
export function cheapestIndex(offers: Offer[]): number { let best = -1; offers.forEach((o, i) => { if (o.inStock && (best < 0 || o.priceMinor < offers[best].priceMinor)) best = i; }); return best; }
/** Sorted by price, in stock first; sponsored never jumps the queue. */
export const byPrice = (offers: Offer[]) => [...offers].sort((a, b) => Number(b.inStock) - Number(a.inStock) || a.priceMinor - b.priceMinor);
export const avgWords = (avg: number | null, count: number) => (count < 3 || avg == null ? (count ? `${count} ${plural(count, 'review', 'reviews')}` : 'No reviews yet') : `${avg.toFixed(1)} out of 5 · ${count} reviews`);
export function reviewProblem(rating: number, text: string): string | null { if (!(Number.isInteger(rating) && rating >= 1 && rating <= 5)) return 'Choose 1 to 5 stars.'; if (text.trim().length > 1000) return 'Up to 1000 letters.'; return null; }
export const isOffer = (x: any): x is Offer => !!x && typeof x.partner?.name === 'string' && Number.isInteger(x.priceMinor) && x.priceMinor >= 0 && typeof x.url === 'string' && typeof x.sponsored === 'boolean' && typeof x.affiliate === 'boolean';
