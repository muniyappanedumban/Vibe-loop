// Live engines: the shop and the food (owner 26 Dec 2026, all OFF; backend app/live27/shop.py). Their pages and the doors to them.
// Everything shown is what the app has already: products, the cart, an order, a checked recipe, the shares of a bill. Nothing here orders or pays; money comes from the server.
import React, { useEffect, useMemo, useRef, useState } from 'react';
import { usePageWindow } from '../../../lib/pageWidth';
import { ScrollView, Text, View } from 'react-native';
import { ApiError, call, useSession } from '../../../lib/api';
import { paiseOf } from '../../../lib/chatToolRules';
import { t as $t, useConfig, useSwitch } from '../../../lib/config';
import { boxOf, cityOf, clothSaid, curtainLive, curtainSale, isCloth, jewelOf, notNatural, type LiveNow, shineOf, doorFacts, drawnOf, albumOf, DISH_KINDS, duelRounds, fetched, fitting, isDish, minuteOf, othersShares, pantry, pictureList, placeIn, spiceOf, tableShares, timed, warmFacts, warmNow, type Dish } from '../../../lib/live27/shopReal';
import { startValues } from '../../../lib/liveEngines';
import { clockTime, dateTime, inr } from '../../../lib/locale';
import { mediaUri } from '../../../lib/mediaUri';
import { ingredientLine, type Recipe } from '../../../lib/myDayRecipes';
import { addToBuy, type Buy } from '../../../lib/myDayRules';
import { dayOf, MY_DAY_KEPT, readMyDayList, saveMyDayList, useMyDayList } from '../../../lib/myDayStore';
import { useGet } from '../../../lib/useGet';
import { keep } from '../../../shop/storeApi';
import { roomSay, type Room } from '../../../engines/roomRules';
import { keepCart, needsSize, putLine, useLoad } from '../../../screens/shop/bits';
import { shop, usePart, useShop } from '../../../shop/api';
import { isVideo, kmText, NOTHING, notNow, spanText, starsText, stepWord } from '../../../shop/rules';
import type { Order, OrderPart, Product, ProductFull } from '../../../shop/types';
import { moduleOfStore } from '../../../lib/tourRoutes';
import { C, S, T } from '../../../theme/tokens';
import { CBtn, CCard, CChip, CInput, ct } from '../../../chat/ui';
import { ListLoading } from '../../ListStates';
import type { MyDayInfo } from '../../MyDayPart';
import type { TagProduct } from '../../ProductTags';
import { Btn, Card, Chip, Field, LoadState, Row, ToggleRow } from '../../UI';
import { useIsFocused } from '@react-navigation/native';
import { useCovered } from '../../VaultGate';
import { LivePhoto } from '../LivePhoto';
import { small } from '../LiveReal';
import type { EnginePage } from './page';
const K = 'app.components.engines.live27.shop.';
const wrap = { flexDirection: 'row', flexWrap: 'wrap', gap: S.sm } as const, gap = { gap: S.md } as const;
const soft = () => [T.small, { color: C.inkSoft }];
const Say = ({ text }: { text: string }) => (text ? <Text style={T.small} accessibilityLiveRegion="polite">{text}</Text> : null);
/** Nothing to show yet: what is missing, and the part of the app where it starts. */
const Start = ({ text, title, go }: { text: string; title?: string; go?: () => void }) => <View style={{ gap: S.sm }}><Text style={T.small}>{text}</Text>{title && go ? <Btn title={title} onPress={go} /> : null}</View>;

/** The pictures of these things for the page, small and four at a time. `at`: which one each thing has. null while they load. */
function usePictures(urls: (string | null | undefined)[], most = 24, side = 260): { album?: string[]; at: number[] } | null {
  const { list, at } = pictureList(urls.map(u => (u && !isVideo(u) ? mediaUri(u) ?? u : null)), most), key = list.join('\n'); const [r, setR] = useState<{ key: string; album?: string[]; to: number[] } | null>(null);
  useEffect(() => { let on = true; (async () => { const got: (string | null)[] = []; for (let i = 0; i < list.length && on; i += 4) (await Promise.allSettled(list.slice(i, i + 4).map(u => small(u, side)))).forEach(q => got.push(q.status === 'fulfilled' ? q.value : null)); if (on) setR({ key, ...albumOf(got) }); })(); return () => { on = false; }; }, [key]);      // eslint-disable-line react-hooks/exhaustive-deps
  return r && r.key === key ? { album: r.album, at: at.map(i => (i < 0 ? -1 : r.to[i] ?? -1)) } : null;
}
/** The person's shopping list of My Day. It stays on this phone, and only where the planner is on and allowed for them. */
function useBuy() {
  const on = useSwitch('myDayPlanner'), g = useGet<MyDayInfo>(on ? '/me/myday' : null), buy = useMyDayList<Buy[]>('shopping', []), p = g.d?.parts.planner; const n = useRef(0); const [said, setSaid] = useState('');
  const ok = on && MY_DAY_KEPT && !!p?.on && p.allowed && buy.ready && !buy.failed;
  // One after the other, each on the list as it is then. As in My Day, only the first of a day counts as a use.
  const line = useRef<Promise<void>>(Promise.resolve()), counted = useRef(''), add = (lines: string[]) => (line.current = line.current.then(async () => { try { if (p?.usesLeft != null && counted.current !== dayOf()) { await call('POST', '/myday/use/planner'); counted.current = dayOf(); }
    const old = await readMyDayList<Buy[]>('shopping', []); await saveMyDayList('shopping', lines.reduce((l, t) => addToBuy(l, t.replace(/,/g, ' '), () => `e${Date.now().toString(36)}${n.current++}`), old)); setSaid($t(K + 'listed', 'It is on your shopping list in My Day.')); } catch (e: any) { setSaid(e?.status ? e.message : $t(K + 'not_kept', 'This phone could not save it. Try again.')); } }));
  return { ok, add, said };
}
/** One more of a product, as the plus of the shop does it. A product with sizes opens instead. */
async function oneMore(p: { id: string; name: string }, navigation: any): Promise<string> {
  try { const c = await shop.cart(); const had = c.parts.flatMap(x => x.lines).find(l => l.productId === p.id && !l.variantId)?.qty ?? 0; await putLine(p.id, null, had + 1); return $t(K + 'in_cart', '{n} is in your cart').replace('{n}', p.name); }
  catch (e: any) { if (needsSize(e)) { navigation.push('ShopProduct', { id: p.id }); return ''; } return e?.message ?? $t(K + 'failed', 'That did not work. Try again.'); }
}
const lookShop = () => $t(K + 'look_shop', 'Look in the shop');

/* ---- an order on its way ---- */
const ON_WAY = ['placed', 'accepted', 'packed', 'picked_up'];
/** The parts of orders one of these pages can show: the one it was opened for, else those on their way. Asked again every 30 seconds, as the order page does. */
function useParts(route: any, fits: (p: OrderPart) => boolean) {
  const id = route?.params?.order as string | undefined, part = route?.params?.part as string | undefined; const [pick, setPick] = useState<string | null>(part ?? null);
  const l = useLoad<Order[]>(() => (id ? shop.order(id).then(o => [o]) : shop.orders('coming', '').then(r => r.items)), [id]); const all = (l.d ?? []).filter(timed).flatMap(o => o.parts.map(p => ({ o, p }))).filter(x => fits(x.p)), one = all.find(x => x.p.id === pick) ?? all[0], live = !!one && ON_WAY.includes(one.p.state);
  useEffect(() => { if (!live) return; const t = setInterval(l.load, 30_000); return () => clearInterval(t); }, [live, l.load]); return { ...l, all, one, setPick };
}
const names = (p: OrderPart) => p.lines.map(l => l.name).join(', ');
const Others = ({ all, one, onPick }: { all: { o: Order; p: OrderPart }[]; one: string; onPick: (id: string) => void }) => (all.length > 1 ? <View><Text style={soft()}>{$t(K + 'other_order', 'Another order')}</Text>{all.filter(x => x.p.id !== one).slice(0, 6).map(x => <Row key={x.p.id} icon="archive" title={names(x.p)} sub={x.p.store.name} onPress={() => onPick(x.p.id)} />)}</View> : null);
function DoorClock({ navigation, route }: any) {
  const { state, all, one, setPick, d } = useParts(route, p => !!doorFacts(p, () => 'x')); if (!d) return state; if (!one) return <Start text={$t(K + 'no_order', 'No order is on its way. When you order in the shop, its clock starts here.')} title={$t(K + 'my_orders', 'My orders')} go={() => navigation.navigate('ShopOrders')} />;
  const { o, p } = one, f = doorFacts(p, s => stepWord(s, $t, fetched(p)))!, a = p.times?.arrive, last = [...p.steps].reverse()[0];
  const note = f.over ? last?.why ?? '' : a?.about && !a.at ? $t(K + 'about_at', 'The shop thinks: about {t}').replace('{t}', clockTime(a.about)) : '';
  return <View style={gap}><LivePhoto key={p.id} engine="doorClock" navigation={navigation} real={{ data: { ...f, note, what: names(p), collect: fetched(p) } }} /><Row icon="archive" title={names(p)} sub={p.store.name} onPress={() => navigation.push('ShopOrder', { id: o.id })} /><Others all={all} one={p.id} onPick={setPick} /></View>;
}
function WarmClock({ navigation, route }: any) {
  const { state, all, one, setPick, d } = useParts(route, p => !!p.store.food && !!warmFacts(p)); const pics = usePictures([one?.p.lines[0]?.picture]); if (!d) return state;
  if (!one) return <Start text={$t(K + 'no_food', 'No food is on its way. When a kitchen packs your order, the minutes start here.')} title={$t(K + 'my_orders', 'My orders')} go={() => navigation.navigate('ShopOrders')} />; if (!pics) return <ListLoading />;
  const { o, p } = one, w = warmFacts(p)!; return <View style={gap}><LivePhoto key={p.id} engine="warmClock" navigation={navigation} real={{ data: { ...w, name: names(p), p: pics.at[0], collect: fetched(p) }, album: pics.album }} />
    <Text style={soft()}>{$t(K + 'warm_why', 'It counts from the minute the kitchen marked it as packed. Nobody measures the food itself.')}</Text><Row icon="archive" title={names(p)} sub={p.store.name} onPress={() => navigation.push('ShopOrder', { id: o.id })} /><Others all={all} one={p.id} onPick={setPick} /></View>;
}
/** Under one part of an order: the ways into these pages, each only when it has something to show. */
export function OrderDoors({ order, p, navigation }: { order: Order; p: OrderPart; navigation: any }) {
  const clock = useSwitch('doorClock'), warm = useSwitch('warmClock'), unbox = useSwitch('unboxMoment'), go = (kind: string) => navigation.navigate('Engines', { kind, order: order.id, part: p.id }); if (order.way === 'outside') return null;
  return <>{clock && timed(order) && ON_WAY.includes(p.state) ? <Chip icon="clock" label={$t(K + 'door', 'See it as a clock')} onPress={() => go('doorClock')} /> : null}{warm && p.store.food && warmNow(p, Date.now()) ? <Chip icon="flame" label={$t(K + 'warm', 'Since the kitchen')} onPress={() => go('warmClock')} /> : null}{unbox && p.state === 'delivered' ? <Chip icon="gift" label={$t(K + 'unbox', 'Unbox it')} onPress={() => go('unboxMoment')} /> : null}</>;
}
function Unbox({ navigation, route }: any) {
  const id = route?.params?.order as string | undefined, l = useLoad<Order | null>(() => (id ? shop.order(id) : Promise.resolve(null)), [id]), p = l.d?.parts.find(x => x.id === route?.params?.part && x.state === 'delivered'), pics = usePictures(p?.lines.slice(0, 3).map(x => x.picture) ?? []);
  if (id && !l.d) return l.state; if (!p) return <LivePhoto engine="unboxMoment" navigation={navigation} />; if (!pics) return <ListLoading />; return <LivePhoto engine="unboxMoment" navigation={navigation} real={{ data: { name: names(p), n: new Set(pics.at.filter(i => i >= 0)).size }, album: pics.album }} />;
}

/* ---- products ---- */
const uniq = (l: Product[]) => [...new Map(l.map(p => [p.id, p])).values()];
function Aisle({ navigation }: any) {
  const l = useLoad(async () => { const h = await shop.home(), all = uniq([...h.near, ...(h.chosen ?? []), ...h.picks]).filter(p => p.price !== null && !notNow(p, $t)).slice(0, 24); shop.cart().then(keepCart).catch(() => {}); return all; }, []); const pics = usePictures((l.d ?? []).map(p => p.picture), 18), bag = useShop(s => s.cart); const [said, setSaid] = useState(''), busy = useRef(false);
  if (!l.d) return l.state; if (l.d.length < 2) return <Start text={$t(K + 'no_goods', 'The shop has too little on its shelves right now.')} title={lookShop()} go={() => navigation.navigate('ShopHome')} />; if (!pics) return <ListLoading />; const items = l.d;
  const pick = async (v: unknown) => { const i = placeIn(v, items.length); if (i === null || busy.current) return; const p = items[i]; if (p.way === 'online') return navigation.push('ShopProduct', { id: p.id }); busy.current = true; setSaid(await oneMore(p, navigation)); busy.current = false; };
  return <View style={gap}><LivePhoto engine="shopAisle" navigation={navigation} onAct={(n, v) => { if (n === 'pick') pick(v); }} real={{ data: { items: items.map((p, i) => ({ name: p.name, price: inr(p.price), p: pics.at[i] })), bag, said }, album: pics.album }} /><Say text={said} /><Btn kind="ghost" icon="shop" title={$t(K + 'my_cart', 'My cart')} onPress={() => navigation.navigate('ShopCart')} />
    <View><Text style={soft()}>{$t(K + 'in_street', 'In this street')}</Text>{items.slice(0, 10).map(p => <Row key={p.id} icon="shop" title={p.name} sub={[inr(p.price), p.store.name].join(' · ')} onPress={() => navigation.push('ShopProduct', { id: p.id })} />)}</View></View>;
}
function Surprise({ navigation }: any) {
  const l = useLoad(async () => { const r = await Promise.all(DISH_KINDS.map(kind => shop.find({ ...NOTHING, kind, km: 10, stock: true }))); return uniq(r.flatMap(x => x.items)).filter(p => isDish(p) && !notNow(p, $t)).slice(0, 18); }, []); const pics = usePictures((l.d ?? []).map(p => p.picture), 18); const [at, setAt] = useState<number | null>(null);
  if (!l.d) return l.state; if (!l.d.length) return <Start text={$t(K + 'no_dish', 'No kitchen near your address sells a dish right now. Without an address in the shop we can’t know what is near.')} title={lookShop()} go={() => navigation.navigate('ShopHome')} />; if (!pics) return <ListLoading />; const one = at === null ? null : l.d[at];
  return <View style={gap}><LivePhoto engine="surpriseDish" navigation={navigation} onAct={(n, v) => { if (n === 'dish') setAt(placeIn(v, l.d!.length)); }} real={{ data: { dishes: l.d.map((p, i) => ({ name: p.name, store: p.store.name, price: inr(p.price), veg: p.veg === 'veg', p: pics.at[i] })) }, album: pics.album }} />
    {one ? <Row icon="flame" title={one.name} sub={[one.store.name, kmText(one.km!)].join(' · ')} onPress={() => navigation.push('ShopProduct', { id: one.id })} /> : <Btn kind="ghost" title={$t(K + 'lift', 'Lift the lid')} onPress={() => setAt(Date.now() % l.d!.length)} />}{l.d.every(p => !p.veg) ? <Text style={soft()}>{$t(K + 'no_mark', 'These kitchens did not mark what is vegetarian. Ask them before you order.')}</Text> : null}</View>;
}
function CartBeat({ navigation }: any) {
  const l = useLoad(() => shop.cart().then(keepCart), []), lines = l.d?.parts.flatMap(p => p.lines).slice(0, 8) ?? [], pics = usePictures(lines.map(x => x.picture)); const [sound, setSound] = useState(false);
  if (!l.d) return l.state; if (!lines.length) return <Start text={$t(K + 'no_cart', 'Your cart is empty. Put something in, and it starts to play.')} title={lookShop()} go={() => navigation.navigate('ShopHome')} />; if (!pics) return <ListLoading />;
  return <View style={gap}><LivePhoto engine="cartBeat" navigation={navigation} sound={sound} real={{ data: { items: lines.map((x, i) => ({ name: [x.name, x.variant].filter(Boolean).join(' · '), p: pics.at[i] })) }, album: pics.album }} /><ToggleRow label={$t(K + 'sound', 'Sound')} value={sound} onChange={setSound} /><Btn kind="ghost" icon="shop" title={$t(K + 'my_cart', 'My cart')} onPress={() => navigation.navigate('ShopCart')} /></View>;
}
function Duel({ navigation, route }: any) {
  const two = useShop(s => s.compare), a = String(route?.params?.a ?? two[0] ?? ''), b = String(route?.params?.b ?? two[1] ?? ''), ok = !!a && !!b && a !== b, swap = route?.params?.swap === true; const l = useLoad<Product[]>(() => (ok ? Promise.all([shop.product(a), shop.product(b)]) : Promise.resolve([])), [a, b]), pics = usePictures((l.d ?? []).map(p => p.picture));
  if (!l.d) return l.state; if (l.d.length < 2) return <Start text={$t(K + 'no_two', 'Pick two products first: open one and tap Compare, then the other.')} title={lookShop()} go={() => navigation.navigate('ShopHome')} />; if (!pics) return <ListLoading />; const [x, y] = l.d;
  const r = duelRounds(x, y, { price: $t(K + 'r_price', 'Price'), stars: $t(K + 'r_stars', 'Stars'), near: $t(K + 'r_near', 'Distance'), money: inr, km: kmText, star: (s, n) => `${s.toFixed(1)} (${n})` }, !swap), rows = [x, y].map(p => <Row key={p.id} icon="shop" title={p.name} sub={[inr(p.price), p.store.name, p.reviews > 0 ? starsText(p.stars, p.reviews, $t) : ''].filter(Boolean).join(' · ')} onPress={() => navigation.push('ShopProduct', { id: p.id })} />);
  if (!r.length) return <View style={gap}><Text style={T.small}>{$t(K + 'no_facts', 'The shops give no fact that both of these have, so there is nothing to compare.')}</Text>{rows}</View>;
  return <View style={gap}><LivePhoto key={x.id + y.id} engine="productDuel" navigation={navigation} real={{ data: { a: { name: x.name, p: pics.at[0] }, b: { name: y.name, p: pics.at[1] }, rounds: r }, album: pics.album }} />{swap ? <Text style={soft()}>{$t(K + 'swap_price', 'The swap costs you what you paid already, so the price has no round.')}</Text> : null}<View>{rows}</View></View>;
}
/** The way into the ring, next to a swap a store offers or on the compare page. */
export function DuelDoor({ a, b, swap, navigation }: { a?: string; b?: string; swap?: boolean; navigation: any }) { const on = useSwitch('productDuel'); return on && a && b && a !== b ? <View style={{ flexDirection: 'row', marginTop: 4 }}><Chip icon="spark" label={$t(K + 'duel', 'Put them in the ring')} onPress={() => navigation.push('Engines', { kind: 'productDuel', a, b, swap })} /></View> : null; }
/** One row into a page of ours: on the shop's home, the cart, shops near. */
export function ShopDoor({ kind, params, navigation }: { kind: 'shopAisle' | 'cartBeat' | 'kitchenCity' | 'surpriseDish' | 'hourMenu'; params?: object; navigation: any }) { const on = useSwitch(kind); const e = on ? shopPages().find(x => x.key === kind) : null; return e ? <Row icon={e.icon} title={e.title} sub={e.sub} onPress={() => navigation.navigate('Engines', { kind, ...params })} /> : null; }

type Group = { id: string; productId: string; need: number; have: number; people: number; state: 'open' | 'full' | 'ended'; mine: number };
/** The group buys of a store as a street, on the store's own page. Joining is the button that is there already. */
export function StreetDeal({ groups, name, onJoin }: { groups: Group[]; name: (id: string) => string; onJoin: (g: any, out: boolean) => void }) {
  const on = useSwitch('groupStreet'), wide = usePageWindow().width - 80; const [id, setId] = useState<string | null>(null); if (!on || !groups.length) return null; const g = groups.find(x => x.id === id);
  return <View style={{ gap: S.sm, marginTop: S.sm }}><Text style={soft()}>{$t(K + 'as_street', 'See it as a street')}</Text><View style={wrap}>{groups.slice(0, 8).map(x => <Chip key={x.id} icon="users" label={name(x.productId)} active={x.id === id} onPress={() => setId(x.id === id ? null : x.id)} />)}</View>
    {g ? <LivePhoto key={g.id} engine="groupStreet" navigation={null} wide={wide} onAct={(n, v) => { if (n === 'join' && g.state === 'open' && v === !g.mine) onJoin(g, !!g.mine); }} real={{ data: { name: name(g.productId), need: g.need, have: g.have, people: g.people, mine: !!g.mine, open: g.state === 'open', note: $t(K + 'no_pay', 'Joining costs nothing. Each orders on their own.') }, look: true }} /> : null}</View>;
}
function City({ navigation }: any) {
  const near = usePart('near'), times = useSwitch('shopLiveMap'); const l = useLoad(async () => { if (!near) return null; const [n, t] = await Promise.all([shop.near(null, 10), times ? shop.live(null, 10).catch(() => null) : null]); return { stores: n.items.filter(s => s.open && moduleOfStore(s.kind) === 'food'), t }; }, [near, times]);
  const m = useMemo(() => new Map((l.d?.t?.stores ?? []).map(s => [s.id, s.minutes])), [l.d]), towers = useMemo(() => cityOf(l.d?.stores ?? [], id => m.get(id)), [l.d, m]); if (!near) return <LoadState empty={$t(K + 'near_off', 'Shops near you is switched off.')} />; if (!l.d) return l.state;
  if (!towers.length) return <Start text={$t(K + 'no_kitchen', 'No kitchen near your address is open now.')} title={$t(K + 'near_me', 'Shops near me')} go={() => navigation.navigate('ShopNear')} />;
  const line = (id: string) => { const s = l.d!.stores.find(q => q.id === id)!, k = m.get(id); return { km: s.km === null ? '' : kmText(s.km), time: k ? $t(K + 'usual', 'usually {t}').replace('{t}', spanText(k, $t)) : $t(K + 'time_no', 'time not known') }; }, open = (id: string) => navigation.navigate('ShopStorePage', { id });
  return <View style={gap}><LivePhoto engine="kitchenCity" navigation={navigation} onAct={(n, v) => { const i = placeIn(v, towers.length); if (n === 'open' && i !== null) open(towers[i].id); }} real={{ data: { list: towers.map(q => { const w = line(q.id); return { name: q.name, x: q.x, y: q.y, near: q.near, fast: q.fast, line: w.km, time: w.time }; }) } }} />
    <View>{towers.slice(0, 12).map(q => { const w = line(q.id); return <Row key={q.id} icon="flame" title={q.name} sub={[w.km, w.time].filter(Boolean).join(' · ')} onPress={() => open(q.id)} />; })}</View></View>;
}
function Paused({ navigation, route }: any) {
  const post = route?.params?.post as string | undefined, l = useLoad<TagProduct[]>(() => (post ? call<{ products: TagProduct[] }>('GET', `/posts/${encodeURIComponent(post)}/products`).then(r => r.products) : Promise.resolve([])), [post]), pics = usePictures((l.d ?? []).map(p => p.picture ?? null)); if (!l.d) return l.state;
  if (!l.d.length) return <Start text={post ? $t(K + 'tags_gone', 'These products are no longer there.') : $t(K + 'no_tags', 'Open a video or a photo with products on it, tap Shop, and choose this.')} />; if (!pics) return <ListLoading />; const items = l.d;
  const open = async (p: TagProduct) => { if (p.shop) { try { await call('POST', `/posts/${post}/products/${p.id}/open`); } catch { l.load(); return; } navigation.navigate('ShopProduct', { id: p.id }); } else if ((p as any).orderInChat) navigation.navigate('BizShop', { id: p.creatorId }); else navigation.navigate('ProductView', { id: p.id, product: p }); };      // the same ways as the list under the post
  return <View style={gap}><LivePhoto engine="pauseShop" navigation={navigation} onAct={(n, v) => { const i = placeIn(v, items.length); if (n === 'open' && i !== null) open(items[i]); }} real={{ data: { items: items.map((p, i) => ({ name: p.title, price: p.price.display, store: p.store?.name ?? '', out: p.stock === 0, p: pics.at[i] })) }, album: pics.album, look: true }} />
    <View>{items.map(p => <Row key={p.id} icon="shop" title={p.title} sub={[p.price.display, p.store?.name].filter(Boolean).join(' · ')} onPress={() => open(p)} />)}</View></View>;
}
export function PauseDoor({ post, navigation }: { post: string; navigation: any }) { const on = useSwitch('pauseShop'); return on ? <View style={{ flexDirection: 'row' }}><Chip icon="spark" label={$t(K + 'pause', 'Pause and look')} onPress={() => navigation.navigate('Engines', { kind: 'pauseShop', post })} /></View> : null; }

/* ---- recipes ---- */
type List = { items: { slug: string; title: string; has?: string[] }[] };
const noRecipes = () => $t(K + 'no_recipes', 'No recipes yet. Each one is checked by a named person before it is shown.');
function Fridge({ navigation }: any) {
  const g = useGet<List>('/myday/recipes'), buy = useBuy(); const [have, setHave] = useState<string[]>([]), [own, setOwn] = useState(''); const all = g.d?.items ?? [], shelf = useMemo(() => pantry(all), [g.d]), fits = fitting(all, have, 5), sent = useConfig(c => (c.cfg.defaults as any)?.social), [most, setMost] = useState(() => Number(startValues('fridgeLight', sent).mx));      // most: how many may be missing, as the picture has it now
  if (g.err && !g.d) return <LoadState err={g.err} onRetry={g.load} />; if (!g.d) return <ListLoading />; if (!shelf.length) return <Start text={noRecipes()} />;
  const flip = (x: string) => setHave(h => (h.includes(x) ? h.filter(y => y !== x) : h.length < 12 ? [...h, x] : h)), open = (slug: string) => navigation.navigate('MyDayRecipes', { slug });
  return <View style={gap}>{have.length ? <LivePhoto engine="fridgeLight" navigation={navigation} onAct={(n, v) => { const i = placeIn(v, fits.length); if (n === 'dish' && i !== null) open(fits[i].slug); if (n === 'most' && typeof v === 'number') setMost(v); }} real={{ data: { have: have.map(name => ({ name, k: drawnOf(name) })), dishes: fits.map((f, i) => ({ name: f.title, miss: f.miss, i })) } }} /> : <Text style={T.small}>{$t(K + 'tick', 'Tick what is at home. The light goes on with the first one.')}</Text>}
    <View style={wrap}>{[...have.filter(x => !shelf.includes(x)), ...shelf].map(x => <Chip key={x} label={x} active={have.includes(x)} onPress={() => flip(x)} />)}</View><Text style={soft()}>{$t(K + 'twelve', 'Up to 12 things. They stay on this page only.')}</Text>
    <View style={{ gap: S.sm }}><Field label={$t(K + 'something', 'Something else at home')} value={own} maxLength={24} onChangeText={setOwn} /><Btn small kind="ghost" title={$t(K + 'add', 'Add')} disabled={!own.trim() || have.length > 11 || have.includes(own.trim())} onPress={() => { flip(own.trim()); setOwn(''); }} /></View>
    {fits.filter(f => f.miss.length <= most).slice(0, 8).map(f => <Row key={f.slug} icon="book" title={f.title} sub={f.miss.length ? $t(K + 'missing', 'Missing: {a}').replace('{a}', f.miss.join(', ')) : $t(K + 'have_all', 'You have everything')} right={buy.ok && f.miss.length ? <Chip icon="plus" label={$t(K + 'to_list', 'To my list')} onPress={() => buy.add(f.miss)} /> : undefined} onPress={() => open(f.slug)} />)}<Say text={buy.said} /></View>;
}
function Apart({ navigation, route }: any) {
  const g = useGet<List>('/myday/recipes'), [slug, setSlug] = useState<string | null>(route?.params?.slug ?? null), at = slug ?? g.d?.items[0]?.slug ?? null, r = useGet<Recipe>(at ? `/myday/recipes/${encodeURIComponent(at)}` : null), buy = useBuy(); const [out, setOut] = useState<Record<string, boolean>>({}); useEffect(() => setOut({}), [at]);
  if (g.err && !g.d) return <LoadState err={g.err} onRetry={g.load} />; if (!g.d) return <ListLoading />; if (!at) return <Start text={noRecipes()} />; if (r.err && !r.d) return <LoadState err={r.err} onRetry={r.load} />; if (!r.d) return <ListLoading />;
  const L = r.d.ingredients, flip = (i: number) => setOut(o => ({ ...o, [i]: !o[i] })), amount = (i: Recipe['ingredients'][number]) => ingredientLine({ ...i, name: ' ' }).trim();
  return <View style={gap}>{L.length > 1 ? <LivePhoto key={at} engine="dishApart" navigation={navigation} onAct={(n, v) => { const i = placeIn(v, Math.min(14, L.length)); if (n === 'part' && i !== null) flip(i); }} real={{ data: { dish: r.d.title, parts: L.slice(0, 14).map((i, k) => ({ name: i.name, amount: amount(i), k: drawnOf(i.name), out: !!out[k] })) } }} /> : null}
    <View style={wrap}>{L.map((i, k) => <Chip key={k} label={ingredientLine(i)} active={!out[k]} onPress={() => flip(k)} />)}</View><Text style={soft()}>{$t(K + 'left_out', 'What you leave out only stays off the list. The recipe was checked with everything in.')}</Text>
    {buy.ok ? <Btn icon="plus" title={$t(K + 'rest', 'Put the rest on my shopping list')} disabled={L.every((_, k) => out[k])} onPress={() => buy.add(L.filter((_, k) => !out[k]).map(ingredientLine))} /> : null}<Say text={buy.said} /><Btn kind="ghost" title={$t(K + 'recipe', 'Open the recipe')} onPress={() => navigation.navigate('MyDayRecipes', { slug: at })} />
    {g.d.items.length > 1 ? <View><Text style={soft()}>{$t(K + 'other_recipe', 'Another recipe')}</Text>{g.d.items.filter(x => x.slug !== at).slice(0, 8).map(x => <Row key={x.slug} icon="book" title={x.title} onPress={() => setSlug(x.slug)} />)}</View> : null}</View>;
}

/* ---- toys that need no facts, and what they can lead to ---- */
const BOX: Record<string, () => string> = { popcorn: () => $t(K + 'b_popcorn', 'Popcorn'), can: () => $t(K + 'b_can', 'Drinks'), choco: () => $t(K + 'b_choco', 'Chocolate'), tub: () => $t(K + 'b_tub', 'Ice cream'), bouquet: () => $t(K + 'b_flowers', 'Flowers'), disco: () => $t(K + 'b_disco', 'Party light'), chips: () => $t(K + 'b_chips', 'Chips'), bread: () => $t(K + 'b_bread', 'Bread'), tomatoes: () => $t(K + 'b_tomato', 'Tomatoes') };
function Party({ navigation }: any) {
  const [v, setV] = useState(''), buy = useBuy(), sells = useSwitch('shop'), list = boxOf(v).filter(x => BOX[x.k]);
  return <View style={gap}><LivePhoto engine="partyBox" navigation={navigation} onAct={(n, x) => { if (n === 'box') setV(String(x)); }} />{list.length ? <Card>{list.map(x => <Row key={x.k} icon="check" title={`${BOX[x.k]()} × ${x.n}`} onPress={sells ? () => navigation.navigate('ShopSearch', { q: BOX[x.k]() }) : undefined} />)}</Card> : null}
    {buy.ok && list.length ? <Btn icon="plus" title={$t(K + 'all_list', 'Put it on my shopping list')} onPress={() => buy.add(list.map(x => `${x.n} ${BOX[x.k]()}`))} /> : null}<Say text={buy.said} /></View>;
}
const DISH: Record<string, () => string> = { momo: () => $t(K + 'd_momo', 'Momo'), ramen: () => $t(K + 'd_ramen', 'Ramen'), biryani: () => $t(K + 'd_biryani', 'Biryani'), dosa: () => $t(K + 'd_dosa', 'Dosa'), samosa: () => $t(K + 'd_samosa', 'Samosa'), pizza: () => $t(K + 'd_pizza', 'Pizza'), sundae: () => $t(K + 'd_sundae', 'Sundae'), jalebi: () => $t(K + 'd_jalebi', 'Jalebi'), popcorn: () => $t(K + 'b_popcorn', 'Popcorn'), burger: () => $t(K + 'd_burger', 'Burger'), coffee: () => $t(K + 'd_coffee', 'Filter coffee') };
const Find1 = ({ dish, navigation }: { dish: string; navigation: any }) => { const on = useSwitch('shop'); return on && DISH[dish] ? <Btn icon="search" title={$t(K + 'find', 'Look for {d} in the shop').replace('{d}', DISH[dish]())} onPress={() => navigation.navigate('ShopSearch', { q: DISH[dish]() })} /> : null; };
function Crave({ navigation }: any) { const [dish, setDish] = useState(''); return <View style={gap}><LivePhoto engine="craveMap" navigation={navigation} onAct={(n, v) => { if (n === 'dish') setDish(String(v)); }} /><Find1 dish={dish} navigation={navigation} /></View>; }
function Hours({ navigation, route }: any) {
  const id = route?.params?.store as string | undefined; const [dish, setDish] = useState<string | number>(''); const l = useLoad<Product[]>(() => (id ? call<{ items: Product[] }>('GET', `/shop/search?store=${encodeURIComponent(id)}&limit=60`).then(r => r.items) : Promise.resolve([])), [id]);
  const made = (l.d ?? []).map(p => ({ p, a: minuteOf(p.madeAt?.from), b: minuteOf(p.madeAt?.to) })).filter((x): x is { p: Product; a: number; b: number } => x.a !== null && x.b !== null).slice(0, 40), pics = usePictures(made.map(x => x.p.picture)); if (id && !l.d) return l.state;
  if (!made.length) return <View style={gap}><LivePhoto engine="hourMenu" navigation={navigation} onAct={(n, v) => { if (n === 'dish') setDish(String(v)); }} /><Find1 dish={String(dish)} navigation={navigation} /></View>; if (!pics) return <ListLoading />; const one = typeof dish === 'number' ? made[dish]?.p : undefined;
  return <View style={gap}><LivePhoto engine="hourMenu" navigation={navigation} onAct={(n, v) => { if (n === 'dish') setDish(typeof v === 'number' ? v : ''); }} real={{ data: { store: made[0].p.store.name, dishes: made.map((x, i) => ({ name: x.p.name, price: inr(x.p.price), from: x.a, to: x.b, p: pics.at[i] })) }, album: pics.album }} />{one ? <Row icon="flame" title={one.name} sub={inr(one.price)} onPress={() => navigation.push('ShopProduct', { id: one.id })} /> : null}
    <Text style={soft()}>{$t(K + 'made_only', 'Only the dishes this store makes at set hours.')}</Text></View>;
}
export function HourDoor({ store, items, navigation }: { store: string; items: any[]; navigation: any }) { return items.some(x => x.madeAt) ? <Card style={{ marginBottom: S.md }}><ShopDoor kind="hourMenu" params={{ store }} navigation={navigation} /></Card> : null; }
function Flame({ navigation }: any) { return <LivePhoto engine="flameDial" navigation={navigation} />; }
/** On a dish whose store gives choices of spice: the same choice, with a flame. Turning it ticks the choice; the choices stay below it. */
export function SpiceDial({ d, picks, onPick }: { d: { name: string; picture: string | null; choices?: { id: string; name: string; price: number }[] }; picks: string[]; onPick: (f: (x: string[]) => string[]) => void }) {
  const on = useSwitch('flameDial'), l = spiceOf(d.choices); const [open, setOpen] = useState(false); if (!on || l.length < 2) return null; return <View style={{ gap: S.sm, marginTop: S.md }}><View style={{ flexDirection: 'row' }}><Chip icon="flame" label={$t(K + 'spice', 'Choose the spice with a flame')} active={open} onPress={() => setOpen(!open)} /></View>{open ? <Dial d={d} l={l} picks={picks} onPick={onPick} /> : null}</View>;
}
function Dial({ d, l, picks, onPick }: { d: { name: string; picture: string | null }; l: { id: string; name: string }[]; picks: string[]; onPick: (f: (x: string[]) => string[]) => void }) {
  const pics = usePictures([d.picture]); if (!pics) return <ListLoading />; const at = l.findIndex(x => picks.includes(x.id)), ids = l.map(x => x.id);
  return <LivePhoto engine="flameDial" navigation={null} bare onAct={(n, v) => { const i = placeIn(v, l.length); if (n === 'level' && i !== null) onPick(x => [...x.filter(y => !ids.includes(y)), ids[i]]); }} real={{ data: { levels: l.map(x => x.name), at, name: d.name, p: pics.at[0] }, album: pics.album, look: true }} />;
}

/* ---- the shared bill of a group chat: inside the chat, so what locks the chat locks it too ---- */
export function DishTable({ cid, members, onClose, show }: { cid: string; members: { id: string; name: string }[]; onClose: () => void; show: (m: string, err?: boolean) => void }) {
  const win = usePageWindow(), on = useSwitch('dishTable'), covered = useCovered(), me = useSession(s => s.accounts.find(a => a.id === s.activeId)); const [L, setL] = useState<Dish[]>([]), [name, setName] = useState(''), [price, setPrice] = useState(''), [who, setWho] = useState<string[]>([]), [vpa, setVpa] = useState<string | null | undefined>(undefined), [typed, setTyped] = useState(''), [busy, setBusy] = useState(false);
  useEffect(() => { if (!on) return; let live = true; call<{ upiId: string | null }>('GET', '/me/upi-id').then(r => { if (live) setVpa(r.upiId); }).catch(e => { if (live) show(e.message, true); }); return () => { live = false; }; }, [on]);      // eslint-disable-line react-hooks/exhaustive-deps
  if (!on || covered || !me) return null; const others = members.filter(m => m.id !== me.id), at = [{ id: me.id, name: $t(K + 'me', 'Me') }, ...others.filter(m => who.includes(m.id))], ids = at.map(p => p.id), sum = tableShares(L, ids), ask = othersShares(sum.of, me.id), paise = paiseOf(price), n = Object.keys(ask.shares).length;
  const run = (p: Promise<any>, then: (r: any) => void) => { if (busy) return; setBusy(true); p.then(then).catch(e => show(e?.message ?? '', true)).finally(() => setBusy(false)); }, flip = (d: number, p: string) => setL(l => l.map((x, i) => (i === d ? { ...x, who: x.who.includes(p) ? x.who.filter(y => y !== p) : [...x.who, p] } : x)));
  const seat = (p: string) => { setWho(w => (w.includes(p) ? w.filter(x => x !== p) : w.length < 7 ? [...w, p] : w)); if (who.includes(p)) setL(l => l.map(d => ({ ...d, who: d.who.filter(x => x !== p) }))); };
  return <CCard style={{ marginBottom: S.sm }}><ScrollView style={{ maxHeight: win.height * 0.5 }} contentContainerStyle={{ gap: S.sm }} keyboardShouldPersistTaps="handled" nestedScrollEnabled>{/* it stands above the message box, so it scrolls inside itself */}<Text style={ct.h3}>{$t(K + 'table', 'Share the bill at the table')}</Text><Text style={ct.small}>{$t(K + 'table_who', 'Who ate with you? Up to 7.')}</Text><View style={wrap}>{others.map(m => <CChip key={m.id} label={m.name} active={who.includes(m.id)} onPress={() => seat(m.id)} />)}</View>
    <CInput label={$t(K + 'dish', 'Dish')} value={name} maxLength={40} onChangeText={setName} /><CInput label={$t(K + 'price', 'Its price in rupees')} keyboardType="decimal-pad" value={price} maxLength={9} onChangeText={setPrice} />
    <CBtn small title={$t(K + 'on_table', 'Put it on the table')} disabled={!name.trim() || !paise || L.length > 11} onPress={() => { setL(l => [...l, { name: name.trim(), price: paise!, who: ids }]); setName(''); setPrice(''); }} />
    {L.length && at.length > 1 ? <LivePhoto key={ids.join()} engine="dishTable" navigation={null} wide={Math.min(280, win.width - 80)} onAct={(k, v) => { const [d, p] = String(v).split(':').map(Number); if (k === 'share' && L[d] && at[p]) flip(d, at[p].id); }} real={{ data: { people: at.map(p => ({ name: p.name, sum: inr(sum.of[p.id]), part: sum.total ? sum.of[p.id] / sum.total : 0 })), dishes: L.map(d => ({ name: d.name, price: inr(d.price), k: drawnOf(d.name), who: at.map(p => d.who.includes(p.id)) })) }, look: true }} /> : null}
    {L.map((d, i) => <View key={i} style={{ gap: S.xs }}><Text style={ct.small}>{d.name} · {inr(d.price)}</Text><View style={wrap}>{at.map(p => <CChip key={p.id} label={p.name} active={d.who.includes(p.id)} onPress={() => flip(i, p.id)} />)}<CChip icon="close" label={$t(K + 'take_off', 'Take it off')} onPress={() => setL(l => l.filter((_, k) => k !== i))} /></View></View>)}
    {L.length && at.length > 1 ? at.map(p => <Text key={p.id} style={ct.small}>{p.name}: {inr(sum.of[p.id])}</Text>) : null}
    {sum.open ? <Text style={ct.small}>{$t(K + 'open_left', '{p} is not shared by anyone yet.').replace('{p}', inr(sum.open))}</Text> : null}{ask.small.length ? <Text style={ct.small}>{$t(K + 'under_one', 'A part under ₹1 can’t be asked for.')}</Text> : null}
    {vpa === null ? <><CInput label={$t('app.chat.Upi.id', 'Your UPI ID')} placeholder={$t("app.components.engines.live27.shop.name_bank", "name@bank")} autoCapitalize="none" autoCorrect={false} value={typed} onChangeText={setTyped} maxLength={320} /><CBtn small title={$t('app.chat.Upi.id_save', 'Save')} disabled={busy || !typed.trim()} onPress={() => run(call('PUT', '/me/upi-id', { upiId: typed.trim() }), r => setVpa(r.upiId))} /></> : null}
    {vpa && n ? <><Text style={ct.small}>{$t(K + 'goes_to', 'Each person is asked for their own part. Goes to {id}').replace('{id}', vpa)}</Text><CBtn small title={$t(K + 'ask_them', 'Ask for the parts in this chat')} disabled={busy || sum.open > 0} onPress={() => run(call('POST', `/conv/${cid}/upi-split`, { total: sum.total, note: L.map(d => d.name).join(', ').slice(0, 80), shares: ask.shares }), onClose)} /></> : null}
    <CBtn small kind="ghost" title={$t('app.chat.Upi.close', 'Close')} onPress={onClose} /></ScrollView></CCard>;
}
export function TableChip({ onPress }: { onPress: () => void }) { const on = useSwitch('dishTable'), upi = useSwitch('chatUpi'), split = useSwitch('splitBill'); return on && upi && split ? <CChip icon="send" label={$t(K + 'table', 'Share the bill at the table')} onPress={onPress} /> : null; }

/* ---- style and shop shows ---- */
const priced = (n: number | null) => (n === null ? '' : inr(n)), still = (p: { pictures?: string[]; picture: string | null }) => [...new Set([...(p.pictures ?? []), p.picture].filter((u): u is string => !!u && !isVideo(u)))];
const FromShop = ({ navigation, text }: { navigation: any; text: string }) => { const on = useSwitch('shop'); return on ? <Start text={text} title={lookShop()} go={() => navigation.navigate('ShopHome')} /> : <Text style={T.body}>{text}</Text>; };
const fromShop = (navigation: any, text: string) => <FromShop navigation={navigation} text={text} />;
const toProduct = (navigation: any, p: { id: string; name: string; price: number | null }) => <Row key={p.id} icon="shop" title={p.name} sub={priced(p.price)} onPress={() => navigation.push('ShopProduct', { id: p.id })} />;
function Fit({ navigation, route }: any) {
  const id = route?.params?.id as string | undefined; const [at, setAt] = useState(0), [pick, setPick] = useState([0, 0]); const l = useLoad(async () => { if (!id) return null; const d = await shop.product(id); if (!still(d).length || !isCloth(d)) return { d, looks: [] };
    const near = await call<{ items: Product[] }>('GET', `/shop/search?store=${encodeURIComponent(d.store.id)}&limit=60`).then(r => r.items, () => [] as Product[]), f = shineOf(clothSaid(d.details)), own = still(d).slice(0, 3).map(u => ({ p: d as Product, u, f })), more = near.filter(p => p.id !== d.id && isCloth(p) && p.price !== null && still(p).length).slice(0, 6 - own.length).map(p => ({ p, u: still(p)[0], f: '' })); return { d, looks: [...own, ...more] }; }, [id]);
  const pics = usePictures((l.d?.looks ?? []).map(x => x.u), 6, 480); const none = $t(K + 'no_cloth', 'Open clothes or a cloth in the shop and choose this there.'); if (!id) return fromShop(navigation, none); if (!l.d) return l.state; if (!l.d.looks.length) return fromShop(navigation, none); if (!pics) return <ListLoading />;
  const looks = l.d.looks.filter((_, i) => pics.at[i] >= 0), all = l.d.looks.map((x, i) => ({ x, p: pics.at[i] })).filter(q => q.p >= 0); if (!looks.length) return <LoadState err={$t(K + 'no_pictures', 'The pictures of the shop did not load.')} onRetry={l.load} />; const now = looks[Math.min(at, looks.length - 1)].p;
  const same = (p: Product) => looks.filter(q => q.p.id === p.id), named = looks.map(q => (same(q.p).length > 1 ? $t(K + 'cloth_pic', '{name}, picture {n}').replace('{n}', String(same(q.p).indexOf(q) + 1)).replace('{name}', () => q.p.name) : q.p.name));
  return <View style={gap}><LivePhoto key={id} engine="fitFilm" navigation={navigation} onAct={(n, v) => { const i = placeIn(v, looks.length); if (n === 'cloth' && i !== null) setAt(i); }} real={{ data: { close: 1, pick, items: all.map(q => ({ name: q.x.p.name, price: priced(q.x.p.price), f: q.x.f, p: q.p })) }, album: pics.album }} />{looks.length > 1 ? <View style={{ gap: 6 }}><Text style={T.small}>{$t(K + 'cloths', 'Cloths to try')}</Text><View style={wrap}>{named.map((n, i) => <Chip key={i} label={n} active={i === Math.min(at, looks.length - 1)} onPress={() => { setAt(i); setPick(q => [i, q[1] + 1]); }} />)}</View></View> : null}{toProduct(navigation, now)}<Text style={soft()}>{$t(K + 'fit_say', 'The cloth is drawn on your photo from the picture of the shop. It does not show the size or how it sits.')}</Text></View>;
}
function ClothTouch({ navigation, route }: any) {
  const id = route?.params?.id as string | undefined, l = useLoad<ProductFull | null>(() => (id ? shop.product(id) : Promise.resolve(null)), [id]), d = l.d, pics = usePictures(d && isCloth(d) ? still(d) : [], 5, 480); const none = $t(K + 'no_cloth', 'Open clothes or a cloth in the shop and choose this there.'); if (!id) return fromShop(navigation, none); if (!d) return l.state; if (!isCloth(d) || !still(d).length) return fromShop(navigation, none); if (!pics) return <ListLoading />;
  const said = clothSaid(d.details), looks = [...new Set(pics.at.filter(i => i >= 0))]; if (!looks.length) return <LoadState err={$t(K + 'no_pictures', 'The pictures of the shop did not load.')} onRetry={l.load} />;
  return <View style={gap}><LivePhoto key={d.id} engine="clothTouch" navigation={navigation} real={{ data: { close: 1, name: d.name, price: priced(d.price), cloth: said, f: shineOf(said), looks }, album: pics.album, look: true }} />{toProduct(navigation, d)}</View>;
}
function JewelLight({ navigation, route }: any) {
  const id = route?.params?.id as string | undefined, l = useLoad<ProductFull | null>(() => (id ? shop.product(id) : Promise.resolve(null)), [id]), d = l.d, j = d ? jewelOf(d.details, d.name) : null, no = d && !j ? stoneSay(d) : '', pics = usePictures(j ? still(d!).slice(0, 1) : []); const none = $t(K + 'no_jewel', 'Open a jewel in the shop whose store wrote down a diamond, ruby, emerald or sapphire, and choose this there.');
  if (!id) return fromShop(navigation, none); if (!d) return l.state; if (!j) return fromShop(navigation, no || none); if (!pics) return <ListLoading />;
  return <View style={gap}><LivePhoto engine="jewelLight" navigation={navigation} real={{ data: { ...j, name: d.name, price: priced(d.price), p: pics.at[0] ?? -1 }, album: pics.album, look: true }} />{toProduct(navigation, d)}<Text style={soft()}>{$t(K + 'jewel_say', 'Stone, size and metal are what the store wrote. The light is drawn; the real stone can look different.')}{j.k ? '' : ` ${$t(K + 'no_metal', 'The store names no metal we can draw, so the ring is only an outline.')}`}</Text></View>;
}
const stoneSay = (d: ProductFull) => { const n = d.details.some(x => /stone|gem/i.test(x.name)) ? notNatural(d.details, d.name) : ''; return n === 'imitation' ? $t(K + 'imitation', 'The store says this stone is an imitation, so it is not drawn like a real one.') : n === 'lab' ? $t(K + 'lab_stone', 'The store says this stone was made in a laboratory, so it is not drawn like a natural one.') : ''; };
/** On a product: what its own pictures and details allow. */
export function ProductShows({ d, navigation }: { d: ProductFull; navigation: any }) {
  const fit = useSwitch('fitFilm'), touch = useSwitch('clothTouch'), jewel = useSwitch('jewelLight'), cloth = isCloth(d) && still(d).length > 0; const door = (kind: string, icon: any, label: string) => <Chip key={kind} icon={icon} label={label} onPress={() => navigation.push('Engines', { kind, id: d.id })} />;
  const l = [fit && cloth ? door('fitFilm', 'user', $t(K + 'd_fit', 'See the cloth on your photo')) : null, touch && cloth ? door('clothTouch', 'spark', $t(K + 'd_touch', 'Touch the cloth')) : null, jewel && jewelOf(d.details, d.name) ? door('jewelLight', 'spark', $t(K + 'd_jewel', 'Turn the stone in the light')) : null].filter(Boolean), no = jewel ? stoneSay(d) : ''; return l.length || no ? <View style={{ gap: 6 }}>{l.length ? <View style={wrap}>{l}</View> : null}{no ? <Text style={soft()}>{no}</Text> : null}</View> : null;
}
function Window({ navigation, route }: any) {
  const id = route?.params?.store as string | undefined; const [at, setAt] = useState(-1); const l = useLoad(async () => { if (!id) return null; const [s, r] = await Promise.all([keep.seen(id) as Promise<{ name: string; open: boolean }>, call<{ items: Product[] }>('GET', `/shop/search?store=${encodeURIComponent(id)}&limit=60`)]); return { s, items: r.items.filter(p => p.price !== null).slice(0, 10) }; }, [id]);
  const pics = usePictures((l.d?.items ?? []).map(p => p.picture), 10); if (!id) return fromShop(navigation, $t(K + 'no_window', 'Open the page of a store in the shop and choose its window there.')); if (!l.d) return l.state; if (!l.d.items.length) return <Start text={$t(K + 'window_empty', 'This store has nothing in its window yet.')} />; if (!pics) return <ListLoading />; const { s, items } = l.d, one = items[at];
  return <View style={gap}><LivePhoto engine="livingWindow" navigation={navigation} onAct={(n, v) => { if (n === 'pick') setAt(placeIn(v, items.length) ?? -1); }} real={{ data: { store: s.name, open: s.open, items: items.map((p, i) => ({ name: p.name, price: priced(p.price), out: p.stock === 0, p: pics.at[i] })) }, album: pics.album, look: true }} />
    {one ? toProduct(navigation, one) : null}<View>{items.filter(p => p !== one).map(p => toProduct(navigation, p))}</View></View>;
}
export function WindowDoor({ store, some, navigation }: { store: string; some: boolean; navigation: any }) { const on = useSwitch('livingWindow'); return on && some ? <View style={{ flexDirection: 'row', marginTop: S.md }}><Chip icon="shop" label={$t(K + 'd_window', 'Look into the window')} onPress={() => navigation.push('Engines', { kind: 'livingWindow', store })} /></View> : null; }

/** Asked again and again while the page is in front; `secs` says when next. The last answer stays when the network is away. */
function useAsk<X>(ask: (() => Promise<X>) | null, secs: (x: X | null) => number, dep: string) {
  const here = useIsFocused(), [d, setD] = useState<X | null>(null), [err, setErr] = useState(''), [turn, setTurn] = useState(0); useEffect(() => { if (!ask || !here) return; let on = true, t: ReturnType<typeof setTimeout> | undefined; const go = async () => { let x: X | null = null; try { x = await ask(); if (on) { setD(x); setErr(''); } } catch (e: any) { if (on) setErr(e?.message ?? $t(K + 'failed', 'That did not work. Try again.')); } if (on) t = setTimeout(go, Math.max(3, secs(x)) * 1000); }; go(); return () => { on = false; if (t) clearTimeout(t); }; }, [dep, here, turn]);      // eslint-disable-line react-hooks/exhaustive-deps
  return { d, err, again: () => setTurn(n => n + 1) };
}
type Planned = { id: string; title: string; at: number; reminders?: number; mine?: boolean; host?: { name: string } };
function Curtain({ navigation, route }: any) { const id = route?.params?.id as string | undefined, live = route?.params?.live as string | undefined; return id ? <SaleCurtain key={id} id={id} navigation={navigation} /> : live ? <LiveCurtain key={live} id={live} navigation={navigation} /> : <Curtains navigation={navigation} />; }
function Curtains({ navigation }: any) {
  const on = useSwitch('scheduledLive'), l = useLoad<Planned[]>(() => (on ? call('GET', '/live/scheduled') : Promise.resolve([])), [on]); if (!l.d) return l.state; const sale = $t(K + 'curtain_how', 'A flash sale with a waiting room gets its curtain on the page of the product. A planned live gets one here.');
  return l.d.length ? <View style={gap}><Text style={T.small}>{sale}</Text><View>{l.d.map(v => <Row key={v.id} icon="bell" title={v.title} sub={dateTime(v.at)} onPress={() => navigation.push('Engines', { kind: 'dropCurtain', live: v.id })} />)}</View></View> : fromShop(navigation, sale);
}
function SaleCurtain({ id, navigation }: { id: string; navigation: any }) {
  const q = useAsk(() => call<Room>('GET', `/shop/products/${encodeURIComponent(id)}/room`).then(r => ({ r, c: curtainSale(r, Date.now()) })), x => x?.r.again ?? 15, id), l = useLoad(() => shop.product(id), [id]), pics = usePictures(l.d ? still(l.d).slice(0, 1) : [], 1, 480); if (!l.d) return l.state; if (!q.d) return q.err ? <LoadState err={q.err} onRetry={q.again} /> : <ListLoading />; if (!pics) return <ListLoading />;
  const { r, c } = q.d, d = l.d, open = () => navigation.push('ShopProduct', { id }); if (!c) return <Start text={r.why === 'sold' ? $t(K + 'curtain_sold', 'Everything of this sale is sold.') : r.why === 'ended' ? $t(K + 'curtain_ended', 'This sale has ended.') : $t(K + 'curtain_gone', 'This sale is no longer planned.')} title={$t(K + 'see_product', 'See the product')} go={open} />;
  const turn = c.turn ? clockTime(c.turn) : '', now = roomSay(r, Date.now() + c.skew), first = $t(K + 'line_first', 'The sale price is for the people in the waiting room first. A few at a time get their turn.');
  const mine = turn ? $t(K + 'your_turn', 'It is your turn. The sale price is yours until {t}.').replace('{t}', turn) : now === 'done' ? $t(K + 'turn_used', 'You have used your turn in this sale.') : now === 'missed' ? $t(K + 'turn_over', 'Your turn is over. You can go to the end of the line.') : now === 'over' ? '' : now === 'line' && r.ahead ? `${first} ${$t(K + 'ahead', 'People before you: {n}').replace('{n}', String(r.ahead))}` : first;
  return <View style={gap}><LivePhoto engine="dropCurtain" navigation={navigation} real={{ data: { ...c, turn, close: 1, name: d.name, price: inr(r.price), at: dateTime(c.from), p: pics.at[0] ?? -1 }, album: pics.album, look: true }} /><Say text={mine} /><Text style={soft()}>{$t(K + 'curtain_true', 'The start, the number left and the people in line come from the store and our server.')}</Text><Btn title={$t(K + 'curtain_line', 'To the product and its waiting room')} onPress={open} /></View>;
}
function LiveCurtain({ id, navigation }: { id: string; navigation: any }) {
  const q = useAsk(() => call<LiveNow>('GET', `/live/scheduled/${encodeURIComponent(id)}`).then(v => ({ c: curtainLive(v, Date.now()), state: v.state as string }), e => { if (e instanceof ApiError && e.status === 404) return { c: null, state: '' }; throw e; }), () => 15, id); if (!q.d) return q.err ? <LoadState err={q.err} onRetry={q.again} /> : <ListLoading />; const { c, state } = q.d;
  if (!c) return <Start text={state === 'missed' ? $t(K + 'live_missed', 'The host did not start this live.') : state === 'off' ? $t(K + 'live_off', 'The host took this live back.') : state === 'over' ? $t(K + 'live_over', 'This live is over.') : $t(K + 'live_none', 'This live is not here.')} title={$t(K + 'live_lane', 'Lives')} go={() => navigation.navigate('Live')} />;
  return <View style={gap}><LivePhoto engine="dropCurtain" navigation={navigation} real={{ data: { ...c, live: true, at: dateTime(c.from), p: -1 }, look: true }} />{c.go ? <Btn title={$t(K + 'join_live', 'Join the live')} onPress={() => navigation.navigate('LiveRoom', { id })} /> : null}</View>;
}
/** In front of a flash sale (its card on the product page) and beside a planned live. */
export function CurtainDoor({ navigation, ...params }: { id?: string; live?: string; navigation: any }) { const on = useSwitch('dropCurtain'); return on ? <Chip icon="spark" label={$t(K + 'd_curtain', 'Wait at the curtain')} onPress={() => navigation.push('Engines', { kind: 'dropCurtain', ...params })} /> : null; }

/** The game of an ad: started by a tap, closed at once, its sponsor always named. It counts nothing and gives nothing. */
export function AdGame({ game, by, name, picture }: { game?: string | null; by: string; name?: string | null; picture: string | null }) {
  const on = useSwitch('playableAd'), [open, setOpen] = useState(false); if (!on || !picture || (game !== 'cold' && game !== 'wipe')) return null;
  return <View style={{ gap: S.sm, padding: S.md }}><View style={wrap}><Chip icon={open ? 'close' : 'spark'} label={open ? $t(K + 'ad_close', 'Close the game') : $t(K + 'ad_play', 'Play with this ad')} active={open} onPress={() => setOpen(!open)} /></View>{open ? <GameNow game={game} by={by} name={name ?? ''} picture={picture} /> : null}</View>;
}
function GameNow({ game, by, name, picture }: { game: string; by: string; name: string; picture: string }) {
  const [rub, setRub] = useState(0), [won, setWon] = useState(false); const pics = usePictures([picture], 1, 480), wide = usePageWindow().width - 96; if (!pics) return <ListLoading />; if (pics.at[0] < 0) return <Say text={$t(K + 'no_picture', 'The picture did not load.')} />;
  return <><LivePhoto engine="playableAd" navigation={null} onAct={(n, v) => { if (n === 'done') setWon(v === true); }} bare wide={Math.min(360, wide)} real={{ data: { close: 1, game, by, name, p: pics.at[0], rub }, album: pics.album, look: true }} /><View style={wrap}><Chip label={won ? $t(K + 'ad_again', 'Play again') : game === 'cold' ? $t(K + 'ad_rub', 'Rub one place') : $t(K + 'ad_wipe', 'Wipe one place')} onPress={() => setRub(n => n + 1)} /></View><Say text={won ? (game === 'cold' ? $t(K + 'ad_cold', 'Ice cold') : $t(K + 'ad_clear', 'All clear')) : ''} /><Text style={soft()}>{$t(K + 'ad_say', 'This is an ad. The game is only for fun: nothing to win, nothing to pay.')}</Text></>;
}

export const shopPages = (): EnginePage[] => [
  { key: 'doorClock', title: $t(K + 't_doorClock', 'Door clock'), sub: $t(K + 's_doorClock', 'Your order on its way, step by step'), icon: 'clock', page: DoorClock },
  { key: 'partyBox', title: $t(K + 't_partyBox', 'Party in a box'), sub: $t(K + 's_partyBox', 'About enough of everything for your night'), icon: 'gift', page: Party },
  { key: 'shopAisle', title: $t(K + 't_shopAisle', 'Endless aisle'), sub: $t(K + 's_shopAisle', 'Walk through a neon street of real products'), icon: 'shop', page: Aisle },
  { key: 'fridgeLight', title: $t(K + 't_fridgeLight', 'Fridge light'), sub: $t(K + 's_fridgeLight', 'What can you cook with what is at home?'), icon: 'bulb', page: Fridge },
  { key: 'cartBeat', title: $t(K + 't_cartBeat', 'Cart beat'), sub: $t(K + 's_cartBeat', 'Your cart plays a small tune'), icon: 'music', page: CartBeat },
  { key: 'productDuel', title: $t(K + 't_productDuel', 'Two in the ring'), sub: $t(K + 's_productDuel', 'Two products, one round for each fact'), icon: 'spark', page: Duel },
  { key: 'unboxMoment', title: $t(K + 't_unboxMoment', 'Unbox'), sub: $t(K + 's_unboxMoment', 'Cut the tape and see it rise'), icon: 'gift', page: Unbox },
  { key: 'dishApart', title: $t(K + 't_dishApart', 'Take it apart'), sub: $t(K + 's_dishApart', 'See what is really in a dish'), icon: 'layers', page: Apart },
  { key: 'craveMap', title: $t(K + 't_craveMap', 'Craving map'), sub: $t(K + 's_craveMap', 'Soft or crunchy, calm or fire?'), icon: 'pin', page: Crave },
  { key: 'surpriseDish', title: $t(K + 't_surpriseDish', 'Lift the lid'), sub: $t(K + 's_surpriseDish', 'A dish from a kitchen near you'), icon: 'spark', page: Surprise },
  { key: 'warmClock', title: $t(K + 't_warmClock', 'Since the kitchen'), sub: $t(K + 's_warmClock', 'How long ago your food was packed'), icon: 'flame', page: WarmClock },
  { key: 'kitchenCity', title: $t(K + 't_kitchenCity', 'Kitchen city'), sub: $t(K + 's_kitchenCity', 'Fly over the kitchens open now'), icon: 'pin', page: City },
  { key: 'flameDial', title: $t(K + 't_flameDial', 'Spice dial'), sub: $t(K + 's_flameDial', 'How hot do you dare?'), icon: 'flame', page: Flame },
  { key: 'pauseShop', title: $t(K + 't_pauseShop', 'Pause and look'), sub: $t(K + 's_pauseShop', 'The products on a video, one at a time'), icon: 'shop', page: Paused },
  { key: 'hourMenu', title: $t(K + 't_hourMenu', 'Hour menu'), sub: $t(K + 's_hourMenu', 'Turn the clock and the dish changes'), icon: 'clock', page: Hours },
  { key: 'fitFilm', title: $t(K + 't_fitFilm', 'Fit film'), sub: $t(K + 's_fitFilm', 'The cloth of a shop on your own photo'), icon: 'user', page: Fit },
  { key: 'clothTouch', title: $t(K + 't_clothTouch', 'Cloth touch'), sub: $t(K + 's_clothTouch', 'Press the cloth and see it move'), icon: 'spark', page: ClothTouch },
  { key: 'jewelLight', title: $t(K + 't_jewelLight', 'Jewel light'), sub: $t(K + 's_jewelLight', 'Turn a stone in the light'), icon: 'spark', page: JewelLight },
  { key: 'livingWindow', title: $t(K + 't_livingWindow', 'Living shopfront'), sub: $t(K + 's_livingWindow', 'Look into the window of a store'), icon: 'shop', page: Window },
  { key: 'dropCurtain', title: $t(K + 't_dropCurtain', 'Curtain before the start'), sub: $t(K + 's_dropCurtain', 'Wait at the curtain and pull it up at the start'), icon: 'bell', page: Curtain },
];
