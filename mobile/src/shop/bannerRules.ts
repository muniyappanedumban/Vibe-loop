// Banners of the shop: the sums and small decisions, without any screen (test/shopBanners.test.ts).
export type Banner = { id: string; version: number; title: string; text: string; media: { url: string; kind: string } | null; cta: { label: string; url?: string | null; deepLink?: string | null } | null; brand: { id: string; name: string }; labelText?: string; label?: string; tone: string; moving: boolean; plays: boolean; sponsored: boolean; why: string[] };
export type Place = { id: string; pos: number; size: 'wide' | 'line' | 'card' | 'slim' | 'tall' | 'full'; every: number | null; items: Banner[] };
export type Page = 'home' | 'kind' | 'search' | 'list' | 'open' | 'foot' | 'side' | 'driver' | 'hood' | 'store' | 'book' | 'lift' | 'desk';
/** The switch a page belongs to: lifts can be open where the shop is not. */
export const partOf = (p: Page): 'lift' | 'shop' => (p === 'lift' || p === 'driver' ? 'lift' : 'shop');

/** White words on these are readable (4.5 to 1 and more at the darker end, where the words stand). */
export const TONES: Record<string, [string, string]> = { a: ['#1F4FD0', '#6A46E0'], b: ['#9C1C35', '#B9531A'], c: ['#0B4A41', '#14735A'], d: ['#3B1B7A', '#A01F8E'], e: ['#12275E', '#2459E0'] };
export const tone = (t: string): [string, string] => TONES[t] ?? TONES.a;
/** The products of a list cut where a banner stands: after every `every` of them, as long as there are banners. */
export function cut<T>(items: T[], every: number | null | undefined, banners: number): { items: T[]; banner: number | null }[] {
  const n = every && every >= 4 ? every : 0; if (!n || !banners) return [{ items, banner: null }];
  const out: { items: T[]; banner: number | null }[] = []; let at = 0, b = 0;
  while (b < banners && items.length - at > n) { out.push({ items: items.slice(at, at + n), banner: b++ }); at += n; }
  if (at < items.length || !out.length) out.push({ items: items.slice(at), banner: null }); return out;
}
/** In a Hood: after how many posts the one paid post stands, or null when the board is too short. Never earlier than after eight. */
export const paidAfter = (p: Pick<Place, 'every'> | undefined, posts: number): number | null => { const n = Math.max(8, p?.every ?? 8); return p && posts >= n ? n : null; };
/** The next one of a moving row; it begins again after the last. */
export const next = (at: number, n: number): number => (n > 1 ? (at + 1) % n : 0);
/** Every `gone` banner out, and places without one. */
export const without = (ps: Place[], gone: string[]): Place[] => ps.map(p => ({ ...p, items: p.items.filter(i => !gone.includes(i.id) && !gone.includes(i.brand.id)) })).filter(p => p.items.length);

export type Unit = 'day' | 'week' | 'month' | 'pack';
export type Pack = { id: string; name: string; days: number | null; total: number | null };
export type Level = { level: string | null; bannerDays: number; bannerDaysLeft: number; packages: Pack[] };
export type Quote = { price: number | null; gst: number | null; total: number | null; inPlan: boolean; why: string | null };
export type FreePlace = { id: string; name: string; page: string; size: string; most: number; needs: null | 'kind' | 'words'; free: number | null; quote: Quote };
export type Booking = { id: string; slot: string; name: string; size: string; areaName: string; from: number; until: number; state: string; reason: string | null; price: number | null; inPlan: boolean; payState: string; mayCancel?: boolean; changeWaits: boolean; creative: { title: string; text: string; button: string; media: string; video: boolean; tone: string };
  seen?: number; taps?: number; watched?: number; orders?: number };
export const canStop = (b: Pick<Booking, 'state'>): boolean => b.state === 'approved' || b.state === 'running';
export const canCancel = (b: Pick<Booking, 'state' | 'mayCancel'>): boolean => b.mayCancel ?? ['draft', 'paying', 'waiting'].includes(b.state);
export const canPay = (b: Pick<Booking, 'state' | 'price'>): boolean => b.state === 'paying' && !!b.price;
export const canChange = (b: Pick<Booking, 'state'>): boolean => canStop(b) || b.state === 'waiting';
/** May it be booked as it stands? Without a price nobody can. */
export const bookable = (p: FreePlace): boolean => !p.needs && (p.free ?? 0) > 0 && p.quote.total !== null;
/** A day in India's time as the server wants it. */
export const day = (ms: number): string => new Date(ms + 19_800_000).toISOString().slice(0, 10);
