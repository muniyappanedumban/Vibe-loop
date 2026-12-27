// Around our own apps (server own_people.py, all OFF): the person's notes, ordering for family, one list in a chat. Pure words and sums here, so they can be tested.
export type T = (k: string, en: string) => string;
export type Food = { eats: '' | 'veg' | 'egg' | 'all' | 'jain'; no: string[]; spice: '' | 'mild' | 'normal' | 'hot'; text: string };
export type Notes = { food: Food; ride: string; gate: { text: string; photo: string | null } };
export type PartKey = 'together' | 'family' | 'lost' | 'notes';
export type Me = { parts: Record<PartKey, { allowed: boolean; on: boolean }>; notes: Notes | null };
export type Who = { id: string; name: string; handle: string; state: 'asked' | 'yes'; notes?: Notes | null };
export type Family = { people: Who[]; asks: Who[]; most: number };
export type Together = { id: string; app: string; place: string; ends: number | null; open: boolean; by: { id: string; name: string }; mine: boolean; fee: number | null; share: number | null; typed: number | null; missing: number; /** shopGroupCart (OFF): a list of a LoopVib store holds real products; done = it is ordered */ store?: { id: string; name: string }; done?: number | null; rows: { id: string; name: string; mine: boolean; text: string; amount: number | null; items?: GroupItem[] }[] };
export type GroupItem = { productId: string; variantId: string; qty: number; picks: string[]; name: string; price: number };
const sameItem = (a: Pick<GroupItem, 'productId' | 'variantId' | 'picks'>, b: typeof a) => a.productId === b.productId && a.variantId === b.variantId && [...a.picks].sort().join() === [...b.picks].sort().join();
/** My line with one more of this, or with n of it; 0 takes it off. The same product with other wishes stays a line of its own. */
export function withItem<X extends Pick<GroupItem, 'productId' | 'variantId' | 'picks' | 'qty'>>(items: X[], x: X, n?: number): X[] {
  const had = items.find(i => sameItem(i, x)); const qty = Math.min(99, n ?? (had?.qty ?? 0) + x.qty);
  return had ? items.map(i => (i === had ? { ...i, qty } : i)).filter(i => i.qty > 0) : qty > 0 ? [...items, { ...x, qty }] : items;
}
export const PART: Record<PartKey, string> = { together: 'ownTogether', family: 'ownFamily', lost: 'ownLost', notes: 'ownNotes' };
export const NONE: Notes = { food: { eats: '', no: [], spice: '', text: '' }, ride: '', gate: { text: '', photo: null } };

export const eats = (t: T): [Food['eats'], string][] => [['veg', t('app.own.p.veg', 'Vegetarian')], ['egg', t('app.own.p.egg', 'Vegetarian and egg')], ['jain', t('app.own.p.jain', 'Jain')], ['all', t('app.own.p.all', 'Everything')]];
export const without = (t: T): [string, string][] => [['onion', t('app.own.p.onion', 'No onion')], ['garlic', t('app.own.p.garlic', 'No garlic')], ['nuts', t('app.own.p.nuts', 'No nuts')], ['milk', t('app.own.p.milk', 'No milk')], ['gluten', t('app.own.p.gluten', 'No wheat')], ['egg', t('app.own.p.no_egg', 'No egg')], ['beef', t('app.own.p.beef', 'No beef')], ['pork', t('app.own.p.pork', 'No pork')]];
export const spice = (t: T): [Food['spice'], string][] => [['mild', t('app.own.p.mild', 'Less spicy')], ['normal', t('app.own.p.normal', 'Normal')], ['hot', t('app.own.p.hot', 'Very spicy')]];

/** The food choices in one line, to read or to paste into the order's note. Empty when nothing is written. */
export function foodLine(f: Food | null | undefined, t: T): string {
  if (!f) return '';
  const say = (all: [string, string][], k: string) => all.find(([x]) => x === k)?.[1] ?? '';
  return [say(eats(t), f.eats), ...f.no.map(n => say(without(t), n)), say(spice(t), f.spice), f.text.trim()].filter(Boolean).join(', ');
}
/** The whole list for the one who orders: names, what they want, and the amount each person typed. */
export function togetherText(o: Together, t: T, money: (p: number) => string): string {
  return [o.place, ...o.rows.map(r => `${r.name}: ${r.text}${r.amount !== null ? ` (${money(r.amount)})` : ''}`)].filter(Boolean).join('\n') || t('app.own.p.nobody', 'Nobody added anything yet');
}
/** Rupees typed by a person, in paise; null while it isn't an amount. */
export function paise(s: string): number | null { const x = s.replace(/[,\s₹]/g, ''); return /^\d{1,6}(\.\d{1,2})?$/.test(x) ? Math.round(Number(x) * 100) : null; }
/** Today's clock times to choose from: the next half hours, never past midnight. */
export function nextTimes(now: number, n = 4): number[] { const half = 1_800_000, first = Math.ceil((now + 600_000) / half) * half, day = new Date(now).getDate(); return Array.from({ length: n }, (_, i) => first + i * half).filter(x => new Date(x).getDate() === day); }
/** What was forgotten, as a message for the ride app. */
export function lostText(b: { what: string; text: string; when: string; ref: string | null }, t: T): string {
  return [t('app.own.p.lost_msg', 'I forgot something in the ride: {w}.').replace('{w}', [b.what, b.text.trim()].filter(Boolean).join(', ')), b.when ? t('app.own.p.lost_when', 'My ride: {t}').replace('{t}', b.when) : '', b.ref ? t('app.own.p.lost_ref', 'Number: {r}').replace('{r}', b.ref) : '', t('app.own.p.lost_ask', 'Please tell me if you found it.')].filter(Boolean).join('\n');
}
/** How far an order or ride is, from 0 to 4; null for one that ended another way or whose state isn't known. */
export const stepOf = (state: string): number | null => ({ placed: 1, accepted: 2, on_the_way: 3, done: 4, delivered: 4 } as Record<string, number>)[state] ?? null;
