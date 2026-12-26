// What the live engines of the shop and the food are told: real facts only, null when there are not enough (test/live27.shop.test.ts). No screen, no words of its own.
import { LEFT, stepsOf } from '../../shop/rules';
import type { Order, OrderPart, PartState, Product, Span, Store } from '../../shop/types';

/** Pictures for the page: each address once, and which one a thing has (-1 = none). The page wants at least two, so a single one is sent twice. */
export function pictureList(urls: (string | null | undefined)[], most = 24): { list: string[]; at: number[] } {
  const list: string[] = [], at = urls.map(u => { if (!u) return -1; const i = list.indexOf(u); if (i >= 0) return i; if (list.length >= most) return -1; list.push(u); return list.length - 1; }); return { list, at };
}
/** What came back, in the page's order: a picture that did not load is left out and its things have none. */
export function albumOf(got: (string | null)[]): { album?: string[]; to: number[] } {
  const album: string[] = [], to = got.map(g => (g ? album.push(g) - 1 : -1)); return album.length ? { album: album.length === 1 ? [album[0], album[0]] : album, to } : { to };
}

const KNOWN: [RegExp, string][] = [[/\bcheese|paneer/, 'f_L_chee'], [/lettuce|cabbage|spinach|palak/, 'f_L_lett'], [/onion/, 'f_L_onio'], [/\bmilk\b/, 'o_milk'], [/\bbreads?\b|\bpav\b|\bbuns?\b/, 'o_bread'], [/\beggs?\b/, 'o_eggs'], [/bananas?/, 'o_banana'], [/tomato/, 'o_tomatoes'], [/avocado/, 'o_avocado'], [/chocolate|cocoa/, 'o_choco'], [/\bchips\b/, 'o_chips'], [/ice ?cream/, 'o_tub'],
  [/biryani/, 'f_biryani'], [/dosa/, 'f_dosa'], [/pizza/, 'f_pizza'], [/ramen|noodle/, 'f_ramen'], [/momo/, 'f_momo'], [/samosa/, 'f_samosa'], [/jalebi/, 'f_jalebi'], [/sundae/, 'f_sundae'], [/coffee/, 'f_coffee'], [/burger/, 'f_burger'], [/popcorn/, 'f_popcorn']];
/** A drawn picture that really is that thing; '' = we have none, so its first letter stands there. */
export const drawnOf = (name: string): string => { const n = name.toLowerCase(); return /powder|sauce|paste|leaves|stem|milkshake|coconut milk/.test(n) ? '' : KNOWN.find(([re]) => re.test(n))?.[1] ?? ''; };

/** Only an order of the shop itself has times: one made outside has none, and one made in a business chat has its state but not when. */
export const timed = (o: Pick<Order, 'id' | 'way'>): boolean => o.way !== 'outside' && !o.id.startsWith('biz-');
/** The buyer fetches it. The code to collect comes only once the store said yes; the way they chose is there from the start. */
export const fetched = (p: Pick<OrderPart, 'collect'> & Partial<Pick<OrderPart, 'service'>>): boolean => p.service === 'collect' || !!p.collect;
/** The way of one part of an order. About-times only where the store's own times say so. */
export function doorFacts(p: Pick<OrderPart, 'state' | 'steps' | 'collect' | 'times'> & Partial<Pick<OrderPart, 'service'>>, word: (s: { state: PartState; at: number | null }) => string): { steps: { name: string; at: number | null; about: number | null }[]; over: boolean } | null {
  let all = stepsOf(fetched(p) && !p.collect ? { ...p, collect: { code: '', until: null } } : p); if (all.length > 7) all = [all[0], ...all.slice(-6)]; const about: Partial<Record<PartState, number | null>> = { packed: p.times?.ready.about, picked_up: p.times?.picked.about, delivered: p.times?.arrive.about };
  if (all.length < 2 || !all[0].at) return null; return { steps: all.map(s => ({ name: word(s), at: s.at, about: s.at ? null : about[s.state] ?? null })), over: LEFT.includes(p.state) };
}
/** When the food was packed, picked up and handed over; null while it is not packed or when the part ended early. */
export function warmFacts(p: Pick<OrderPart, 'state' | 'steps'>): { packed: number; left: number | null; here: number | null } | null {
  if (LEFT.includes(p.state)) return null; const at = (s: PartState) => [...p.steps].reverse().find(x => x.state === s)?.at ?? null, packed = at('packed'); return packed ? { packed, left: at('picked_up'), here: at('delivered') } : null;
}
/** Food out of the kitchen for hours is no longer a question of minutes. */
export const warmNow = (p: Pick<OrderPart, 'state' | 'steps'>, now: number): boolean => { const w = warmFacts(p); return !!w && now - w.packed < 4 * 3_600_000; };

export type Round = { name: string; a: string; b: string; w: 0 | 1 | -1 };
type Duel = Pick<Product, 'price' | 'stars' | 'reviews' | 'km'>;
/** One round for each fact both have. Lower price, more stars and the nearer store come out ahead; the same is the same. */
export function duelRounds(a: Duel, b: Duel, say: { price: string; stars: string; near: string; money: (n: number) => string; km: (n: number) => string; star: (s: number, n: number) => string }, price = true): Round[] {
  const ahead = (x: number, y: number): 0 | 1 | -1 => (x === y ? -1 : x > y ? 0 : 1), out: Round[] = [];
  if (price && a.price !== null && b.price !== null) out.push({ name: say.price, a: say.money(a.price), b: say.money(b.price), w: ahead(-a.price, -b.price) });
  if (a.stars !== null && b.stars !== null && a.reviews > 0 && b.reviews > 0) out.push({ name: say.stars, a: say.star(a.stars, a.reviews), b: say.star(b.stars, b.reviews), w: ahead(a.stars, b.stars) });
  if (a.km !== null && b.km !== null) { const x = say.km(a.km), y = say.km(b.km); out.push({ name: say.near, a: x, b: y, w: x === y ? -1 : ahead(-a.km, -b.km) }); }
  return out;
}

export type Tower = { id: string; name: string; x: number; y: number; near: number | null; fast: number | null };
/** The open kitchens on a 16 x 16 town as they lie to each other. Each keeps its own square: a taken one gives the nearest free one. */
export function cityOf(stores: Pick<Store, 'id' | 'name' | 'lat' | 'lng' | 'km'>[], minutes: (id: string) => Span | null | undefined): Tower[] {
  const s = stores.filter((q): q is typeof q & { lat: number; lng: number } => q.lat !== null && q.lng !== null).slice(0, 24); if (!s.length) return [];
  const la = s.map(q => q.lat), lo = s.map(q => q.lng), a0 = Math.min(...la), a1 = Math.max(...la), o0 = Math.min(...lo), o1 = Math.max(...lo), used = new Set<number>(), kms = s.map(q => q.km ?? NaN).filter(Number.isFinite), far = Math.max(...kms, 0.1);
  const mins = new Map(s.map(q => { const m = minutes(q.id); return [q.id, m && m.unit !== 'day' ? (m.from + m.to) / 2 : null] as const; })), slow = Math.max(1, ...[...mins.values()].filter((v): v is number => v !== null));
  return s.map(q => { const X = a1 === a0 && o1 === o0 ? 7 : 2 + (o1 === o0 ? 5.5 : (q.lng - o0) / (o1 - o0) * 11), Y = a1 === a0 ? 7 : 2 + (a1 - q.lat) / (a1 - a0) * 11; let best = 0, d = 1e9;
    for (let i = 0; i < 256; i++) if (!used.has(i)) { const k = Math.hypot(i % 16 - X, Math.floor(i / 16) - Y); if (k < d) { d = k; best = i; } } used.add(best); const m = mins.get(q.id) ?? null;
    return { id: q.id, name: q.name, x: best % 16, y: Math.floor(best / 16), near: q.km === null ? null : 1 - q.km / far * 0.85, fast: m === null ? null : 1 - m / slow * 0.85 }; });
}

export type Dish = { name: string; price: number; who: string[] };
/** Each dish is split between those who share it, to the paisa: what doesn't divide goes one paisa each to the first of them. A dish nobody shares counts for nobody. */
export function tableShares(dishes: Dish[], people: string[]): { of: Record<string, number>; total: number; open: number } {
  const of: Record<string, number> = Object.fromEntries(people.map(p => [p, 0])); let total = 0, open = 0;
  for (const d of dishes) { const w = people.filter(p => d.who.includes(p)); total += d.price; if (!w.length) { open += d.price; continue; } const each = Math.floor(d.price / w.length); w.forEach((p, i) => { of[p] += each + (i < d.price - each * w.length ? 1 : 0); }); }
  return { of, total, open };
}
/** What goes to the split of the chat: the others' parts. Under a rupee can't be asked for. */
export const othersShares = (of: Record<string, number>, me: string): { shares: Record<string, number>; small: string[] } => { const r = Object.entries(of).filter(([p, n]) => p !== me && n > 0); return { shares: Object.fromEntries(r.filter(([, n]) => n >= 100)), small: r.filter(([, n]) => n < 100).map(([p]) => p) }; };

/** "chips:4,can:12" from the page: only things we know, whole numbers. */
export function boxOf(v: unknown): { k: string; n: number }[] { return typeof v !== 'string' ? [] : v.split(',').map(s => s.split(':')).filter(([k, n]) => /^[a-z]{2,12}$/.test(k ?? '') && /^\d{1,3}$/.test(n ?? '') && +n > 0).map(([k, n]) => ({ k, n: +n })); }

const plain = (s: string) => s.toLowerCase().replace(/\(.*?\)/g, ' ').replace(/[^\p{L}\p{M}\p{N} ]/gu, ' ').replace(/\s+/g, ' ').trim();
/** "Onion" is at home for "Onions, sliced", and "Rice" for "Basmati rice": what is at home is the whole thing asked for, or its last words. "Rice" is not for "Rice flour", nor "Milk" for "Coconut milk". */
const HOW = new Set(['raw', 'fresh', 'chopped', 'sliced', 'grated', 'big', 'small', 'large', 'medium']);
/** A word in front that makes it another thing, and last words that say only the form: flour, paste, powder. */
const OTHER = new Set(['coconut', 'almond', 'soy', 'soya', 'oat', 'cashew', 'condensed', 'peanut', 'cocoa', 'sweet', 'spring', 'bell', 'ice', 'sesame', 'olive', 'mustard', 'chilli', 'chili', 'puffed', 'beaten', 'flattened', 'coffee', 'cauliflower', 'vegan']), FORM = new Set(['flour', 'sauce', 'paste', 'powder', 'seed', 'leave', 'leaf', 'water', 'juice', 'masala', 'vinegar', 'stock', 'syrup', 'soda', 'extract', 'essence']);
export function sameThing(have: string, asked: string): boolean {
  const w = (s: string) => plain(s.split(',')[0]).split(' ').filter(x => x && !HOW.has(x)).map(x => (x.length > 3 ? x.replace(/(?:oes|s)$/, m => (m === 'oes' ? 'o' : '')) : x)), a = w(have), b = w(asked), more = b.length - a.length; if (!a.length || more < 0) return false;
  if (!more) return [...a].sort().join(' ') === [...b].sort().join(' '); return a.every((x, i) => x === b[more + i]) && !b.slice(0, more).some(x => OTHER.has(x)) && !(a.length === 1 && FORM.has(a[0]));
}
/** Checked recipes by what is missing, the fewest first. */
export function fitting(recipes: { slug: string; title: string; has?: string[] }[], have: string[], most: number): { slug: string; title: string; miss: string[] }[] {
  return recipes.filter(r => r.has?.length).map(r => ({ slug: r.slug, title: r.title, miss: r.has!.filter(x => !have.some(h => sameThing(h, x))), n: r.has!.length })).filter(r => r.miss.length < r.n && r.miss.length <= most).sort((a, b) => a.miss.length - b.miss.length || a.title.localeCompare(b.title)).map(({ n: _n, ...r }) => r);
}
/** What the recipes ask for most often, each name once. */
export function pantry(recipes: { has?: string[] }[], most = 40): string[] { const n = new Map<string, { name: string; n: number }>(); for (const r of recipes) for (const x of new Set(r.has ?? [])) { const k = plain(x); if (!k) continue; const o = n.get(k); if (o) o.n++; else n.set(k, { name: x.trim(), n: 1 }); } return [...n.values()].sort((a, b) => b.n - a.n || a.name.localeCompare(b.name)).slice(0, most).map(x => x.name); }

const HOT: [RegExp, number][] = [[/\b(no|not|zero|without)\b.*\b(spic|chil|mirch|hot|heat)/, 0], [/\bplain\b/, 0], [/\b(less|low|little|light(ly)?)\b.*\b(spic|chil|hot)|\bmild\b/, 1], [/\bmedium\b/, 2], [/\b(extra|very|super|double)\b.*\b(spic|chil|mirch|hot)/, 4], [/\b(extreme|volcano|fire|insane)\b/, 5], [/\bspicy\b|\bhot\b/, 3]];
/** The choices of a dish that say how hot it is, calm to fire; fewer than two = there is nothing to dial. "Medium" alone is a size, so it counts only next to a word about spice. */
export function spiceOf(choices: { id: string; name: string }[] | undefined): { id: string; name: string }[] {
  const l = (choices ?? []).map(c => ({ c, r: HOT.find(([re]) => re.test(c.name.toLowerCase()))?.[1] })).filter((x): x is { c: { id: string; name: string }; r: number } => x.r !== undefined); if (!l.some(x => x.r !== 2 && /spic|chil|mirch|mild|hot/.test(x.c.name.toLowerCase()))) return [];
  const one = [...l].sort((a, b) => a.r - b.r).map(x => ({ id: x.c.id, name: x.c.name })); return new Set(l.map(x => x.r)).size > 1 && one.length <= 6 ? one : [];      // two of the same heat both stay, so turning the dial can untick either; more than six do not fit
}
/** Where a dish can be filed: cooked meals and home food are two kinds side by side. Batter and pickles are food, but no dish. */
export const DISH_KINDS = ['meals', 'food'];
export const isDish = (p: Pick<Product, 'kind' | 'km' | 'price'>): boolean => p.km !== null && p.price !== null && !['food.batter', 'food.pickles'].includes(p.kind ?? '');
/** "07:30" → 450; null when it is no time. */
export const minuteOf = (s: unknown): number | null => { const m = typeof s === 'string' ? /^([01]?\d|2[0-4]):([0-5]\d)$/.exec(s) : null; const n = m ? +m[1] * 60 + +m[2] : null; return n === null || n > 1440 ? null : Math.min(n, 1439); };
/** A touch on the page: a number that really is a place in the list. */
export const placeIn = (v: unknown, n: number): number | null => (typeof v === 'number' && Number.isInteger(v) && v >= 0 && v < n ? v : null);

/* ---- style and shop shows ---- */
type Fact = { name: string; value: string };
const fact = (l: Fact[], re: RegExp): string => l.find(x => re.test(x.name.trim()) && x.value.trim())?.value.trim() ?? '';
/** Clothes and cloth, by the kind the store filed it under, or because the store answered the question "Cloth". Shoes are no cloth. */
export const isCloth = (p: { kind?: string; details?: Fact[] }): boolean => p.kind !== 'fashion.shoes' && (/^fashion(\.|$)/.test(p.kind ?? '') || !!fact(p.details ?? [], /^(cloth|fabric)$/i));
export const clothSaid = (l: Fact[]): string => fact(l, /^(cloth|fabric)$/i);
const SHINES: [RegExp, string][] = [[/velvet/, 'Velvet'], [/sequin|mirror ?work|sitara/, 'Sequins'], [/brocade|zari|banaras|kanchi|kanjee/, 'Brocade'], [/denim|jean/, 'Denim'], [/cotton|linen|khadi|ikat|wool|jute|muslin|\bmul(mul)?\b/, 'Ikat'], [/silk|satin|pattu/, 'Silk'], [/handloom/, 'Ikat']];      // a silk may be a mulberry silk and come from a handloom
/** How a cloth takes the light, from the store's own word for it; '' = the store does not say. */
export const shineOf = (said: string): string => { const s = said.toLowerCase(); return SHINES.find(([re]) => re.test(s))?.[1] ?? ''; };

const STONES = [/\bdiamonds?\b|\bheera\b/, /\brub(y|ies)\b/, /\bemeralds?\b/, /\bsapphires?\b/], NOT_STONE = /\b(no|not|without|glass|crystals?|zircons?|moissanites?|doublets?|swarovski|look|like|colou?r)\b|\bdiamond[- ]cut\b/;
const IMITATION = /\b(imitation|fake|faux|nakli|rhinestones?|american diamonds?|cz|c\.z\.?|cubic|zirconia|simulat(ed|ion|ant)|artificial)\b/, SHORT = /\b(american|a\.?d|paste)\b/, LAB = /\b(lab|laborator(y|ies)|synthetic|hpht|cvd|man[- ]?made)\b/;
export type Jewel = { m: number; stone: string; size: string; metal: string; /** '' = the store names no metal we can draw: no colour is claimed */ k: 'gold' | 'rose' | 'white' | '' };
/** What the store says is no natural stone: an imitation, or a stone grown in a laboratory. Neither is drawn as the real thing. '' = it says nothing of the kind. */
export const notNatural = (l: Fact[], title = ''): 'imitation' | 'lab' | '' => { const said = (t: string) => t.toLowerCase().replace(/\b(no|not|non|never|without)\b[- ]*\w*([- ]\w+)?/g, ''), s = l.filter(x => /stone|gem|diamond|quality|type/i.test(x.name)).map(x => said(x.value)).join(' · '), all = `${said(title)} · ${s}`; return IMITATION.test(all) || SHORT.test(s) ? 'imitation' : LAB.test(all) ? 'lab' : ''; };
/** What the store wrote about the stone. null = it is none of the four, or the store does not say: then there is nothing to draw. */
export function jewelOf(l: Fact[], title = ''): Jewel | null {
  const stone = fact(l, /^(main )?(stone|gem(stone)?)$/i), s = stone.toLowerCase().replace(/\bemerald[- ]cut\b/, ''); if (!stone || NOT_STONE.test(s) || notNatural(l, title)) return null; const hits = STONES.map((re, i) => (re.test(s) ? i : -1)).filter(i => i >= 0); if (hits.length !== 1) return null;
  const metal = fact(l, /^metal$/i), w = metal.toLowerCase(); return { m: hits[0], stone, size: fact(l, /^((stone|gem) (size|weight)|carats?)$/i), metal, k: /rose/.test(w) ? 'rose' : /white|silver|platinum|steel/.test(w) ? 'white' : /gold|brass/.test(w) ? 'gold' : '' };
}

type RoomNow = { open: boolean; from: number; until: number; left: number; waiting: number; price: number; now?: number; state?: string; turnUntil?: number | null };
const skewOf = (now: number | undefined, phone: number) => (now ? Math.round((now - phone) / 1000) * 1000 : 0);      // rounded to a second, so a slow network does not make the clock jump
export type SaleNow = { from: number; until: number; left: number; wait: number; skew: number; /** until when it is this person's turn, 0 = it is not */ turn: number; /** the sale price is for the people in line first */ line: boolean };
/** A flash sale with its waiting room behind the curtain. The server's clock decides. */
export function curtainSale(r: RoomNow, phone: number): SaleNow | null {
  if (!r.open || !(r.from > 0)) return null; const skew = skewOf(r.now, phone), turn = r.state === 'turn' && (r.turnUntil ?? 0) > phone + skew ? r.turnUntil! : 0; return { from: r.from, until: r.until, left: r.left, wait: r.waiting, skew, turn, line: !turn && r.state !== 'done' };
}
/** One announced live, as the server tells it (GET /live/scheduled/{id}). */
export type LiveNow = { id: string; title: string; at: number; startedAt?: number | null; reminders?: number; state: 'planned' | 'late' | 'live' | 'missed' | 'over' | 'off'; now: number };
/** Behind the curtain: still waiting, late, or on because its host really started it. null = there is nothing to wait for. */
export const curtainLive = (v: LiveNow, phone: number): { name: string; from: number; asked: number; go: boolean; late: boolean; skew: number } | null =>
  (v.state === 'planned' || v.state === 'late' || v.state === 'live' ? { name: v.title, from: v.at || v.startedAt || 1, asked: v.state === 'live' ? 0 : v.reminders ?? 0, go: v.state === 'live', late: v.state === 'late', skew: skewOf(v.now, phone) } : null);
