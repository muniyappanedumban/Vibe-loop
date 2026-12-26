// The shop, the buyer's side: small rules without a screen (test/shopRules.test.ts).
import type { Cart, Cost, OrderPart, PartState, PayWay, Product } from './types';
type T = (key: string, english: string) => string;
export type Find = { q: string; kind: string | null; sort: Sort; min: number | null; max: number | null; reach: string | null; shop: string | null; km: number | null; stock: boolean; stars: number | null; cuisine: string | null; veg: Veg | null };
export type Veg = 'veg' | 'egg' | 'nonveg';
export type Sort = 'best' | 'trending' | 'cheap' | 'dear' | 'new' | 'stars';
export const NOTHING: Find = { q: '', kind: null, sort: 'best', min: null, max: null, reach: null, shop: null, km: null, stock: false, stars: null, cuisine: null, veg: null };
/** Finding food (shopFoodFind): what is asked of the places near a person. */
export type FoodAsk = { food: boolean; open: boolean; way: 'collect' | 'table' | null; cuisine: string | null; veg: Veg | null; q: string };
export const ANY_FOOD: FoodAsk = { food: true, open: false, way: null, cuisine: null, veg: null, q: '' };
export const nearQuery = (a: FoodAsk | null): string => (!a ? '' : [a.food ? '&food=1' : '', a.open ? '&open=1' : '', a.way ? `&way=${a.way}` : '', a.cuisine ? `&cuisine=${encodeURIComponent(a.cuisine)}` : '', a.veg ? `&veg=${a.veg}` : '', a.q.trim() ? `&q=${encodeURIComponent(a.q.trim().slice(0, 80))}` : ''].join(''));
/** The question to the server: only what was chosen. Rupees on the screen, paise on the wire. */
export const findQuery = (f: Find, cursor?: string | null): string => {
  const p: [string, string][] = [];
  if (f.q.trim()) p.push(['q', f.q.trim().slice(0, 80)]);
  if (f.kind) p.push(['kind', f.kind]);
  if (f.sort !== 'best') p.push(['sort', f.sort]);
  if (f.min !== null) p.push(['min', String(f.min * 100)]);
  if (f.max !== null) p.push(['max', String(f.max * 100)]);
  if (f.reach) p.push(['reach', f.reach]);
  if (f.shop) p.push(['shop', f.shop]);
  if (f.km !== null) p.push(['km', String(f.km)]);
  if (f.stock) p.push(['stock', '1']);
  if (f.stars !== null) p.push(['stars', String(f.stars)]);
  if (f.cuisine) p.push(['cuisine', f.cuisine]);
  if (f.veg) p.push(['veg', f.veg]);
  if (cursor) p.push(['cursor', cursor]);
  return p.map(([k, v]) => `${k}=${encodeURIComponent(v)}`).join('&');
};
/** How many filters are chosen (the words, the kind and the order are not filters). */
export const filtersOn = (f: Find): number => [f.min !== null || f.max !== null, f.reach, f.shop, f.km !== null, f.stock, f.stars !== null, f.cuisine, f.veg].filter(Boolean).length;
/** Percent off, rounded down so it never promises more than it is; null when there is nothing off. */
export const percentOff = (price: number | null, was: number | null): number | null => { if (price === null || was === null || was <= price || price < 0) return null; const n = Math.floor(((was - price) * 100) / was); return n > 0 ? n : null; };
/** "4.6 from 38": no stars are shown before somebody gave one. */
export const starsText = (stars: number | null, n: number, t: T): string => (stars === null || n < 1 ? t('app.shop.rules.no_reviews', 'No reviews yet') : n === 1 ? t('app.shop.rules.from_one', '{s} stars, 1 review').replace('{s}', stars.toFixed(1)) : t('app.shop.rules.from', '{s} stars, {n} reviews').replace('{s}', stars.toFixed(1)).replace('{n}', String(n)));
export const kmText = (km: number): string => (km < 1 ? `${Math.max(50, Math.round(km * 20) * 50)} m` : `${km < 10 ? km.toFixed(1) : Math.round(km)} km`);
/** May it go into the cart? The other store's own page is not bought here; a shop's price that is not set can't be bought. */
export const canBuy = (p: Pick<Product, 'way' | 'price' | 'stock' | 'storeOpen' | 'wait'>): boolean => p.way !== 'online' && !p.wait && p.storeOpen !== false && p.price !== null && p.price >= 0 && (p.stock === null || p.stock > 0);
/** Why it can't be ordered now, in words; null = it can. Out of stock is said first: the store opening again doesn't help there. */
export const notNow = (p: Pick<Product, 'way' | 'stock' | 'storeOpen' | 'opensAt' | 'wait'>, t: T): string | null => (p.way === 'online' ? null : p.stock === 0 ? t('app.shop.rules.out', 'Out of stock') : p.wait ? p.wait : p.storeOpen === false ? (p.opensAt ? t('app.shop.rules.opens', 'Opens at {t}').replace('{t}', p.opensAt) : t('app.shop.rules.closed', 'Closed now')) : null);
/** One more or one less: never below 0 and never above what is left. */
export const nextQty = (now: number, by: 1 | -1, max: number | null): number => Math.max(0, Math.min(now + by, max === null ? 999 : Math.min(999, max)));
/** The lines of the cost have to add up to the total the person pays; if they don't, the order can't be placed. */
export const addsUp = (costs: Cost[], total: number): boolean => costs.every(c => Number.isInteger(c.amount)) && Number.isInteger(total) && total >= 0 && costs.reduce((a, c) => a + c.amount, 0) === total;
/** What still stops this cart, in order; null = it can go on. */
export const cartStop = (c: Cart): 'empty' | 'line' | 'limit' | 'sum' | null => (!c.parts.some(p => p.lines.length) ? 'empty' : c.parts.some(p => p.lines.some(l => l.problem || l.qty < 1 || (l.max !== null && l.qty > l.max))) ? 'line' : c.parts.some(p => p.limit) ? 'limit' : !addsUp(c.costs, c.total) ? 'sum' : null);
export const wayStop = (c: Cart): 'address' | 'way' | null => (c.parts.some(p => !p.ways.some(w => w.id === p.way && w.open)) ? 'way' : !c.address && c.parts.some(p => p.way !== 'collect') ? 'address' : null);
export const openPay = (w: PayWay[]): PayWay[] => w.filter(x => x.open);
export const PIN = /^[1-9]\d{5}$/;
export const LEFT: PartState[] = ['refused', 'cancelled', 'came_back'];
/** The steps of a part as a line: done ones with their time, then the ones to come. A part that ended early shows only what happened. */
export const stepsOf = (p: Pick<OrderPart, 'state' | 'steps' | 'collect'>): { state: PartState; at: number | null; why?: string }[] => {
  const done = p.steps.map(s => ({ state: s.state, at: s.at as number | null, ...(s.why ? { why: s.why } : null) }));
  if (LEFT.includes(p.state)) return done;
  const all: PartState[] = p.collect ? ['placed', 'accepted', 'packed', 'delivered'] : ['placed', 'accepted', 'packed', 'picked_up', 'delivered'];
  const last = Math.max(-1, ...done.map(s => all.indexOf(s.state)));
  return [...done, ...all.slice(last + 1).map(state => ({ state, at: null }))];
};
export const stateWord = (s: PartState, t: T, collect = false): string => ({ placed: t('app.shop.rules.placed', 'Waiting for the shop'), accepted: t('app.shop.rules.accepted', 'Accepted'), packed: collect ? t('app.shop.rules.ready', 'Ready to collect') : t('app.shop.rules.packed', 'Packed'),
  picked_up: t('app.shop.rules.on_the_way', 'On the way'), delivered: collect ? t('app.shop.rules.collected', 'Collected') : t('app.shop.rules.delivered', 'Delivered'), refused: t('app.shop.rules.refused', 'The shop said no'), cancelled: t('app.shop.rules.cancelled', 'Cancelled'), came_back: t('app.shop.rules.came_back', 'Came back') })[s];
/** A step that is behind us reads as what happened, not as waiting. */
export const stepWord = (s: { state: PartState; at: number | null }, t: T, collect = false): string => (s.state === 'placed' && s.at !== null ? t('app.shop.rules.ordered', 'Ordered') : stateWord(s.state, t, collect));
/** Two to four products side by side. */
export const pickCompare = (ids: string[], id: string): string[] => (ids.includes(id) ? ids.filter(x => x !== id) : ids.length >= 4 ? ids : [...ids, id]);
/** How many cards fit next to each other. */
export const columns = (w: number): number => (w >= 1000 ? 5 : w >= 760 ? 4 : w >= 560 ? 3 : 2);
/** 420 → "7:00 am", in India's time. */
export const minuteText = (m: number): string => `${Math.floor(m / 60) % 12 || 12}:${String(m % 60).padStart(2, '0')} ${m >= 720 ? 'pm' : 'am'}`;
/** Tomorrow in India as 0 (Monday) to 6 (Sunday), as the server counts. */
export const nextDay = (now: number): number => (new Date(now + 19_800_000 + 86_400_000).getUTCDay() + 6) % 7;
export const isVideo = (url: string | null): boolean => !!url && /\.(mp4|mov|webm|m4v)(\?|$)/i.test(url);
/** The way it was paid, in plain words. */
export const payWord = (id: string, t: T): string => ({ cash: t('app.shop.rules.cash', 'Cash when it comes'), store: t('app.shop.rules.pay_store', 'As agreed with the shop'), upi: 'UPI', cards: t('app.shop.rules.cards', 'Card'), card: t('app.shop.rules.cards', 'Card'), wallet: t('app.shop.rules.wallet', 'Wallet') } as Record<string, string>)[id] ?? t('app.shop.rules.online', 'Online');
/** LoopVib staff can be asked when the shop said no, or said nothing for two days. */
export const canAskStaff = (p: { state: string; at: number } | null, now: number): boolean => !!p && (p.state === 'refused' || (p.state === 'open' && now > p.at + 172_800_000));

/** "10 to 14 minutes", "2 to 4 days"; one number when both ends are the same. */
export function spanText(s: { from: number; to: number; unit?: 'minute' | 'day' }, t: (k: string, en: string) => string): string {
  const a = Math.max(0, Math.min(s.from, s.to)), b = Math.max(s.from, s.to), n = a === b ? String(a) : t('app.shop.a_to_b', '{a} to {b}').replace('{a}', String(a)).replace('{b}', String(b));
  if (s.unit === 'day') return b === 1 && a === 1 ? t('app.shop.day_one', '1 day') : t('app.shop.days_n', '{n} days').replace('{n}', n);
  return a === b && a === 1 ? t('app.shop.minute_one', '1 minute') : t('app.shop.minutes_n', '{n} minutes').replace('{n}', n);
}
/** An order or ride of our own app (the OneTap list) that fits what the person typed in My orders. */
export const ownFits = (o: { name: string; ref: string | null; text?: string | null }, q: string): boolean => { const w = q.trim().toLowerCase(); return !w || [o.name, o.ref ?? '', o.text ?? ''].some(x => x.toLowerCase().includes(w)); };

/** Free drivers stand in the middle of their PIN code, so several share one spot: one mark with a number, never a pile. */
export function spots(d: { lat: number; lng: number }[]): { lat: number; lng: number; n: number }[] {
  const by = new Map<string, { lat: number; lng: number; n: number }>(); for (const x of d) { const k = `${x.lat},${x.lng}`, y = by.get(k); if (y) y.n++; else by.set(k, { lat: x.lat, lng: x.lng, n: 1 }); } return [...by.values()];
}

/** shopRefundSteps: Asked, On the way, Refunded, each with its day when the server has one. Cash goes back by hand, so it has one step. A stopped one ends the line. */
export const refundLine = (r: { asked: number | null; byHand: boolean; sent: number | null; done: number | null; stopped: boolean; stoppedAt: number | null }, t: T): { word: string; at: number | null; on: boolean; bad?: boolean }[] =>
  r.byHand ? [{ word: t('app.shop.rf_asked', 'Asked'), at: r.asked, on: true }, { word: t('app.shop.rf_hand', 'The shop gives it back in cash'), at: null, on: false }]
    : [{ word: t('app.shop.rf_asked', 'Asked'), at: r.asked, on: true }, ...(r.stopped ? [{ word: t('app.shop.rf_stopped', 'Not sent yet. LoopVib staff are looking at it'), at: r.stoppedAt, on: true, bad: true }]
      : [{ word: t('app.shop.rf_way', 'On the way'), at: r.sent, on: r.sent !== null || r.done !== null }, { word: t('app.shop.rf_done', 'Refunded'), at: r.done, on: r.done !== null }])];
/** shopAddressReach: one sentence for an address. far wins: one store that can't come is what the buyer must know. Nothing when the server said nothing about it. */
export const reachWord = (stores: { name: string; reach: 'yes' | 'far' | 'collect' | null }[], t: T): { text: string; bad: boolean } | null => {
  const far = stores.filter(s => s.reach === 'far'), only = stores.filter(s => s.reach === 'collect');
  if (far.length) return { text: (far.length === stores.length && stores.length > 1 ? t('app.shop.reach_none', 'No store in your cart delivers here') : t('app.shop.reach_far', '{n} doesn’t deliver here').replace('{n}', far.map(s => s.name).join(', '))), bad: true };
  if (only.length) return { text: t('app.shop.reach_collect', '{n}: collect from the store only').replace('{n}', only.map(s => s.name).join(', ')), bad: false };
  return stores.length && stores.every(s => s.reach === 'yes') ? { text: stores.length > 1 ? t('app.shop.reach_all', 'All stores deliver here') : t('app.shop.reach_yes', 'Delivers here'), bad: false } : null;
};

/** Until when a buyer may cancel, from each shop's own rule: some let you cancel after their yes, until it is packed. */
export function cancelWords(shops: { name: string; after: boolean }[], t: (k: string, d: string) => string): string {
  const after = shops.filter(x => x.after);
  if (!after.length) return t('app.shop.cancel_until_yes', 'You can cancel until the shop accepts. After that, ask the shop.');
  if (after.length === shops.length) return t('app.shop.cancel_until_packed', 'You can cancel until the order is packed.');
  return t('app.shop.cancel_mixed', 'You can cancel until the shop accepts. At {s} you can cancel until it is packed.').replace('{s}', after.map(x => x.name).join(', '));
}
