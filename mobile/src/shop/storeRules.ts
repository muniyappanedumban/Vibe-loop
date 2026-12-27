// The store's own side: the rules the screens follow, without a screen (test/storeRules.test.ts).
import { DAYS, type Ask, type Day, type Hours, type Item, type ItemState, type MyStore, type PartState, type Step, type StoreKind, type StoreOrder } from './storeTypes';

export const newKey = (): string => `${Date.now().toString(36)}-${Math.random().toString(36).slice(2, 10)}-${Math.random().toString(36).slice(2, 6)}`;

/** "1,250.50" typed in rupees → paise. null: nothing written. undefined: not an amount. */
export function toPaise(t: string): number | null | undefined {
  const x = t.replace(/[₹,\s]/g, ''); if (!x) return null; if (!/^\d{1,8}(\.\d{1,2})?$/.test(x)) return undefined; const n = Math.round(Number(x) * 100); return n > 0 ? n : undefined;
}
export const fromPaise = (p: number | null | undefined): string => (p == null ? '' : p % 100 ? (p / 100).toFixed(2) : String(p / 100));
export const toCount = (t: string): number | null | undefined => { const x = t.trim(); return !x ? null : /^\d{1,6}$/.test(x) ? Number(x) : undefined; };

// ---- opening hours ----
export const goodTime = (t: string): string | null => { const m = /^(\d{1,2})(?:[:.](\d{2}))?$/.exec(t.trim()); if (!m) return null; const h = +m[1], n = +(m[2] ?? 0); return h <= 24 && n < 60 && h * 60 + n <= 1440 ? `${String(h).padStart(2, '0')}:${String(n).padStart(2, '0')}` : null; };
export const sameDays = (days: readonly Day[], from: string, to: string): Hours => Object.fromEntries(days.map(d => [d, [[from, to]]]));
/** Days next to each other with the same times together: [[['mon','tue'], '09:00–20:00'], …]. Closed days are left out. */
export function hourLines(h: Hours): { days: Day[]; times: string }[] {
  const out: { days: Day[]; times: string }[] = []; let last = '';
  for (const d of DAYS) { const s = (h[d] ?? []).map(x => x.join('–')).join(', '); if (s && s === last) out[out.length - 1].days.push(d); else if (s) out.push({ days: [d], times: s }); last = s; }
  return out;
}

// ---- opening a store ----
export const STEPS = (k: StoreKind | null): ('who' | Step | 'look')[] => ['who', ...(k?.asks ?? []), 'look'];
/** What a step still needs, by name; nothing = go on. */
export function missing(step: string, s: Partial<MyStore>): string[] {
  const no: string[] = [];
  if (step === 'who') { if (!s.kind) no.push('kind'); if ((s.name ?? '').trim().length < 2) no.push('name'); }
  if (step === 'place') { if ((s.address ?? '').trim().length < 5) no.push('address'); if (!/^[1-9]\d{5}$/.test(s.pin ?? '')) no.push('pin'); if (s.lat == null) no.push('map'); }
  if (step === 'hours' && !hourLines(s.hours ?? {}).length) no.push('hours');
  if (step === 'ways' && !s.services?.length) no.push('services');
  if (step === 'site' && !/^https:\/\/[^\s/]+\.[^\s/]+/.test(s.siteUrl ?? '') && s.kind === 'brand') no.push('site');
  return no;
}
/** Brands and creators may have no shop people walk into: the server still wants hours, so "all day" is sent and said. */
export const ALL_DAY = sameDays(DAYS, '00:00', '24:00');
export const bodyOf = (s: Partial<MyStore>): Partial<MyStore> => ({ name: s.name?.trim(), kind: s.kind, ...(s.about?.trim() ? { about: s.about.trim() } : {}), ...(s.logo ? { logo: s.logo } : {}), ...(s.address?.trim() ? { address: s.address.trim() } : {}), ...(s.pin ? { pin: s.pin } : {}),
  ...(s.lat != null ? { lat: s.lat, lng: s.lng } : {}), hours: hourLines(s.hours ?? {}).length ? s.hours : ALL_DAY, services: s.services ?? [], orderWays: s.orderWays ?? ['loopvib'], ...(s.siteUrl ? { siteUrl: s.siteUrl } : {}), ...(s.appUrl ? { appUrl: s.appUrl } : {}),
  selfDelivery: !!s.selfDelivery, ...(s.quickKm ? { quickKm: s.quickKm } : {}), ...(s.parentId ? { parentId: s.parentId } : {}) });
/** What the contact of a store still needs (shopContact, OFF). */
export const contactLacks = (c: { name: string; phone: string; email: string }): string[] => [...(c.name.trim().length < 2 ? ['name'] : []), ...(!/^[6-9]\d{9}$/.test(c.phone) ? ['phone'] : []), ...(c.email && !/^[^@\s]+@[^@\s]+\.[^@\s]+$/.test(c.email) ? ['email'] : [])];
/** The server asks once more when a price moves a lot (priceJump, OFF): what it says about it, or null for any other answer. */
export const jumpOf = (e: any): { name: string; was: number; now: number; percent: number } | null => (e?.status === 409 && e?.body?.detail?.code === 'price_jump' ? e.body.detail : null);
export const working = (s: MyStore): boolean => s.state === 'open' || s.state === 'paused';
export const sees = (role: string, page: 'orders' | 'products' | 'stock' | 'money' | 'people' | 'settings' | 'offers' | 'kitchen' | 'visits'): boolean => role === 'owner' || (role === 'manager' && page !== 'people') ||
  ({ orders: ['orders', 'help', 'accounts'], products: ['products'], stock: ['stock', 'products', 'orders'], money: ['accounts'], people: [], settings: [], offers: ['products', 'accounts'], kitchen: ['orders', 'products'], visits: ['orders'] } as Record<string, string[]>)[page].includes(role);

// ---- products ----
export type Draft = { key: string; id?: string; name: string; price: string; was: string; stock: string; unit: string; kindId: string | null; pictures: string[]; about: string; brand: string; barcode: string; sku: string; hsn: string; gst: string; details: Record<string, string>;
  noReturn: boolean; returnDays: string; age18: boolean; most: string; lowAt: string; bulk: { from: string; price: string }[]; offeredLater: boolean; why?: string };
export const draft = (o: Partial<Draft> = {}): Draft => ({ key: newKey(), name: '', price: '', was: '', stock: '', unit: '', kindId: null, pictures: [], about: '', brand: '', barcode: '', sku: '', hsn: '', gst: '', details: {}, noReturn: false, returnDays: '', age18: false, most: '', lowAt: '', bulk: [], offeredLater: false, ...o });
export const draftOf = (p: Partial<Item> & { stock?: number | null }): Draft => draft({ ...(p.id ? { id: p.id } : {}), name: p.name ?? '', price: fromPaise(p.price), was: fromPaise(p.was), stock: p.onHand != null ? String(p.onHand) : p.stock != null ? String(p.stock) : '', unit: p.unit ?? '', kindId: p.kindId ?? null,
  pictures: p.pictures ?? [], about: p.about ?? '', brand: p.brand ?? '', barcode: p.barcode ?? '', sku: p.sku ?? '', hsn: p.hsn ?? '', gst: p.gstBps == null ? '' : String(p.gstBps / 100), details: Object.fromEntries((p.details ?? []).map(d => [d.name, d.value])), noReturn: !!p.noReturn,
  returnDays: p.returnDays == null ? '' : String(p.returnDays), age18: !!p.age18, most: p.mostPerOrder == null ? '' : String(p.mostPerOrder), lowAt: p.lowAt == null ? '' : String(p.lowAt), bulk: (p.bulk ?? []).map(b => ({ from: String(b.from), price: fromPaise(b.price) })), offeredLater: !!p.offeredLater });
/** What is missing or wrong, by the field's name. `asks`: the questions of its kind; a `must` one without an answer is missing too. */
export function lacks(d: Draft, asks: Ask[] = []): string[] {
  const no: string[] = []; const price = toPaise(d.price), was = toPaise(d.was);
  if (d.name.trim().length < 2) no.push('name'); if (!price) no.push('price'); if (was === undefined || (was && price && was < price)) no.push('was'); if (!d.pictures.length) no.push('photo'); if (!d.kindId) no.push('kind'); if (toCount(d.stock) === undefined) no.push('stock');
  if (d.gst && !/^\d{1,2}(\.\d{1,2})?$/.test(d.gst)) no.push('gst'); if (d.barcode && !/^\d{1,14}$/.test(d.barcode)) no.push('barcode'); if (d.hsn && !/^\d{1,8}$/.test(d.hsn)) no.push('hsn');
  for (const a of asks) if (a.must && !d.details[a.name]?.trim()) no.push(a.name);
  if (d.bulk.some(b => !(Number(b.from) >= 2) || !toPaise(b.price))) no.push('bulk');
  return no;
}
export const bodyOfItem = (d: Draft, isNew: boolean) => ({ name: d.name.trim(), price: toPaise(d.price) ?? null, was: toPaise(d.was) ?? null, pictures: d.pictures, kindId: d.kindId, unit: d.unit.trim(), about: d.about.trim(), brand: d.brand.trim(), barcode: d.barcode.trim(), sku: d.sku.trim(), hsn: d.hsn.trim(),
  gstBps: d.gst ? Math.round(Number(d.gst) * 100) : null, details: Object.entries(d.details).filter(([, v]) => v.trim()).map(([name, value]) => ({ name: name.slice(0, 40), value: value.trim().slice(0, 200) })), noReturn: d.noReturn, returnDays: d.noReturn ? null : toCount(d.returnDays) ?? null, age18: d.age18,
  mostPerOrder: toCount(d.most) || null, offeredLater: d.offeredLater, bulk: d.bulk.map(b => ({ from: Number(b.from), price: toPaise(b.price)! })), ...(isNew ? { ...(toCount(d.stock) != null ? { stock: toCount(d.stock)! } : {}), ...(toCount(d.lowAt) != null ? { lowAt: toCount(d.lowAt)! } : {}) } : {}) });
/** Two groups become one product: the first keeps its words, empty fields take the other's. At most ten photos. */
export const join = (ds: Draft[], a: number, b: number): Draft[] => { if (a === b || !ds[a] || !ds[b]) return ds; const x = ds[a], y = ds[b]; const one = { ...y, ...Object.fromEntries(Object.entries(x).filter(([, v]) => v !== '' && v !== null)), details: { ...y.details, ...x.details }, pictures: [...x.pictures, ...y.pictures].slice(0, 10) } as Draft; return ds.map((d, i) => (i === a ? one : d)).filter((_, i) => i !== b); };
/** One photo leaves its product and becomes a product of its own, right after it. */
export const split = (ds: Draft[], at: number, url: string): Draft[] => (ds[at]?.pictures.length > 1 ? ds.flatMap((d, i) => (i === at ? [{ ...d, pictures: d.pictures.filter(p => p !== url) }, draft({ pictures: [url], kindId: d.kindId })] : [d])) : ds);
export const ITEM_WORD: Record<ItemState, string> = { draft: 'Not sent', waiting: 'Being checked', live: 'Live', hidden: 'Hidden', refused: 'Not accepted', blocked: 'Blocked' };

// ---- orders ----
export const PART_WORD: Record<PartState, string> = { placed: 'New', accepted: 'To pack', packed: 'Ready', picked_up: 'On the way', delivered: 'Delivered', refused: 'Not taken', cancelled: 'Cancelled', came_back: 'Came back' };
export const STEP_OF: Partial<Record<PartState, string>> = { accepted: 'accept', refused: 'refuse', packed: 'packed', picked_up: 'picked_up', delivered: 'delivered', came_back: 'came_back', cancelled: 'cancel' };
/** What the store may do now, the main thing first. */
export function steps(o: Pick<StoreOrder, 'state' | 'next' | 'service' | 'needs'>): { to: PartState; label: string; kind: 'main' | 'quiet' | 'no'; asks: 'photo' | 'why' | 'code' | null }[] {
  const L: Partial<Record<PartState, string>> = { accepted: 'Accept', packed: o.state === 'came_back' ? 'Send it again' : 'Packed', picked_up: o.service === 'courier' ? 'Given to the courier' : 'It is on the way', delivered: 'Handed over', came_back: 'It came back', refused: "Can't do it", cancelled: 'Cancel the order' };
  const order: PartState[] = ['accepted', 'packed', 'picked_up', 'delivered', 'came_back', 'refused', 'cancelled'];
  return order.filter(t => o.next.includes(t)).map((to, i) => ({ to, label: L[to]!, kind: to === 'refused' || to === 'cancelled' ? 'no' : i === 0 ? 'main' : 'quiet', asks: to === 'packed' ? 'photo' : to === 'delivered' ? ((o.service === 'collect' ? o.needs?.collect : o.needs?.door) === false ? 'photo' : 'code') : ['refused', 'cancelled', 'came_back'].includes(to) ? 'why' : null }));
}
/** The ground of an open store's card: always the same for one kind, always light enough for dark letters. */
const GROUNDS = ['#FFB21E', '#8FD3FF', '#C8F04A', '#FF8B5A', '#B99CFF', '#19C8B6'];
export const groundOf = (kind: string): string => GROUNDS[[...kind].reduce((a, c) => (a * 31 + c.charCodeAt(0)) % 9973, 7) % GROUNDS.length];
/** Heights of the bars of a price over time, 10 to 44. */
export const barsOf = (p: number[]): number[] => { const lo = Math.min(...p), hi = Math.max(...p); return p.map(x => hi === lo ? 27 : Math.round(10 + ((x - lo) / (hi - lo)) * 34)); };
/** Minutes left to answer; null = no end, 0 = over. */
export const leftMin = (by: number | null, now = Date.now()): number | null => (by == null ? null : Math.max(0, Math.ceil((by - now) / 60000)));
export const isoDay = (t = Date.now()): string => new Date(t + 5.5 * 3600_000).toISOString().slice(0, 10);      // the day in India

/** A real day written as 2027-01-14. */
export const goodDay = (d: string): boolean => /^\d{4}-\d{2}-\d{2}$/.test(d) && !Number.isNaN(Date.parse(d + 'T00:00:00Z')) && new Date(d + 'T00:00:00Z').toISOString().slice(0, 10) === d;
export const dayBefore = (d: string): string => new Date(Date.parse(d + 'T00:00:00Z') - 86400_000).toISOString().slice(0, 10);
export const hostOf = (url: string): string => /^https?:\/\/(?:[^/@]*@)?([^/:?#]+)/i.exec(url)?.[1].replace(/^www\./, '') ?? '';
/** PIN codes typed with commas or spaces; a half one is left out until it is whole. */
export const pinsOf = (t: string) => [...new Set(t.match(/(?<!\d)[1-9]\d{5}(?!\d)/g) ?? [])].slice(0, 50);
/** "07:00": two digits, a colon, two digits. */
export const isTime = (x: string): boolean => /^([01]\d|2[0-3]):[0-5]\d$/.test(x);
/** "2026-12-24 10:00" (or only the day) -> the moment, on this phone's clock; undefined = not a real day. */
export const readDay = (x: string): number | undefined => { const m = /^(\d{4})-(\d{2})-(\d{2})(?:[ T](\d{2}):(\d{2}))?$/.exec(x.trim()); if (!m) return undefined; const [y, mo, d, h, mi] = [m[1], m[2], m[3], m[4] ?? '0', m[5] ?? '0'].map(Number); const t = new Date(y, mo - 1, d, h, mi); return t.getFullYear() === y && t.getMonth() === mo - 1 && t.getDate() === d && t.getHours() === h && t.getMinutes() === mi ? t.getTime() : undefined; };
export const dayText = (ms: number | null): string => { if (!ms) return ''; const t = new Date(ms), p = (n: number) => String(n).padStart(2, '0'); return `${t.getFullYear()}-${p(t.getMonth() + 1)}-${p(t.getDate())} ${p(t.getHours())}:${p(t.getMinutes())}`; };
/** shopQuickStock: sold out when every size that is on (or the product itself) is counted and none is free. Not counted = in stock. */
export const soldOut = (i: { stock: number | null; variants: { active: boolean; stock: number | null }[] }): boolean => { const on = i.variants.filter(v => v.active); return on.length ? on.every(v => v.stock === 0) : i.stock === 0; };

export const isHub = (s: MyStore) => s.settings.hub === true;
/** The stores stock may go to from here: same owner, same main store, and one of the two is a hub. The server has the same rule. */
export const hubsFor = (s: MyStore, all: MyStore[]): MyStore[] => all.filter(x => x.id !== s.id && (x.parentId ?? x.id) === (s.parentId ?? s.id) && (isHub(x) || isHub(s)));
