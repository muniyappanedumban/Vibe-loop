import { cancelWords } from '../../shop/cancelRule';
import { ShopHeader as Header } from './bits';
import { linkInk } from '../../lib/linkInk';
// The shop: cart, where and when, how to pay, and the order placed (features.shop, OFF). One payment for many shops; every charge is shown before it.
import { vfs, vsp } from '../../theme/tokens';
import React, { useEffect, useRef, useState } from 'react';
import { Pressable, Text, View } from 'react-native';
import { C, S, T } from '../../theme/tokens';
import { Btn, Card, Chip, Field, LoadState, Row, ToggleRow, useToast } from '../../components/UI';
import { FieldRow } from '../../components/FieldRow';
import { Icon } from '../../components/Icon';
import { inDigits, inr, validINPhone, clockTime, dateTime } from '../../lib/locale';
import { t as $t, useSwitch } from '../../lib/config';
import { PhoneField } from '../../components/PhoneField';
import { LocationPicker } from '../../components/LocationPicker';
import { PaySheet } from '../../components/PaySheet';
import { openPaymentResult } from '../../lib/payResult';
import { SellerPay } from '../../components/DirectPay';
import { When } from '../MyPlans';
import { cancelWords as freeWords, cartStop, nextQty, openPay, PIN, reachWord, wayStop } from '../../shop/rules';
import { shop, usePart, useShop } from '../../shop/api';
import type { Address, AddressReach, Cart, Line, Order, Pay } from '../../shop/types';
import { ShopDoor } from '../../components/engines/live27/shop';
import { MoreForLess, useWarm } from '../../components/WarmLook';
import { AddressHelp, CarryHelp, ForgotSomething } from '../../handy/live/Shop';
import { bold, Costs, failed, gap, head, keepCart, Pic, putLine, rupees, ShopPage, useLoad, useSoft, wrap } from './bits';

const stopText = (c: Cart): string | null => ({ empty: $t('app.shop.stop_empty', 'Your cart is empty.'), line: $t('app.shop.stop_line', 'One product can’t be ordered as it is. Change it or take it out.'), limit: $t('app.shop.stop_limit', 'This order is too small, too big or too far. See the note at the shop.'), sum: $t('app.shop.stop_sum', 'The total isn’t right. Pull down to load it again.') } as const)[cartStop(c) ?? 'empty'];
/** What the shop's limits say about this part, or how much more brings a cheaper delivery. */
function PartNote({ p }: { p: Cart['parts'][number] }) {
  const l = p.limit; const amt = (n?: number) => inr(n ?? 0); const warm = useWarm();
  if (l) return <Text accessibilityLiveRegion="polite" style={{ color: C.danger, marginTop: 6 }}>{l.why === 'least' ? $t('app.shop.limit_least', 'Orders start at {a} here. Add {m} more.').replace('{a}', amt(l.amount)).replace('{m}', amt(l.more)) : l.why === 'most' ? $t('app.shop.limit_most', 'One order can be {a} at most here. Take something out.').replace('{a}', amt(l.amount)) : $t('app.shop.limit_far', 'This shop delivers up to {k} km. Collect it, or choose another address.').replace('{k}', String((l.metres ?? 0) / 1000))}</Text>;
  if (warm && p.next) return <MoreForLess more={p.next.more} free={p.next.fee === 0} have={p.lines.reduce((n, x) => n + x.price * x.qty, 0)} />;
  return p.next ? <Text style={[T.small, { marginTop: 6 }]}>{p.next.fee === 0 ? $t('app.shop.more_free', 'Add {m} more and delivery is free.').replace('{m}', amt(p.next.more)) : $t('app.shop.more_less', 'Add {m} more and delivery is {f}.').replace('{m}', amt(p.next.more)).replace('{f}', amt(p.next.fee))}</Text> : null;
}
/** shopDishTimes, shopBigOrders (OFF): how long the kitchen needs, and whether so many pieces need notice. */
function KitchenNote({ p, later }: { p: Cart['parts'][number]; later?: number | null }) {
  if (p.big && !(later && later >= p.big.ready)) return <Text accessibilityLiveRegion="polite" style={{ color: C.danger, marginTop: 6 }}>{$t('app.shop.big_notice', 'A big order: from {n} pieces this shop needs {h} hours of notice. Order it for {t} or later.').replace('{n}', String(p.big.from)).replace('{h}', String(p.big.hours)).replace('{t}', dateTime(p.big.ready, { weekday: 'short', day: 'numeric', month: 'short', hour: 'numeric', minute: '2-digit' }))}</Text>;
  return p.makeMin ? <Text style={[T.small, { marginTop: 6 }]}>{$t('app.shop.make_min', 'About {n} minutes to make').replace('{n}', String(p.makeMin))}</Text> : null;
}
/** shopStreetFee (OFF): the server says what this home pays of the shared delivery, or when the homes are counted. */
function StreetNote({ p }: { p: Cart['parts'][number] }) {
  const r = p.street; if (!r) return null;
  return <Text style={[T.small, { marginTop: 6 }]}>{r.phase === 'gather' ? $t('app.shop.street_wait', 'Your street run counts the homes at {t}. Order after that and share the delivery fee.').replace('{t}', clockTime(r.at)) : p.way === 'standard' ? $t('app.shop.street_now', '{n} homes share the delivery: you save {p}. Order before {t}.').replace('{n}', String(r.homes)).replace('{p}', inr(r.saved)).replace('{t}', clockTime(r.at)) : $t('app.shop.street_way', '{n} homes share the normal delivery until {t}. Choose it to share the fee.').replace('{n}', String(r.homes)).replace('{t}', clockTime(r.at))}</Text>;
}
function LineRow({ l, busy, onQty, onOpen, onLater }: { l: Line; busy: boolean; onQty: (n: number) => void; onOpen: () => void; onLater?: () => void }) {
  const soft = useSoft(); const less = nextQty(l.qty, -1, l.max), more = nextQty(l.qty, 1, l.max); const b = { width: 44, height: 44, borderRadius: 22, alignItems: 'center' as const, justifyContent: 'center' as const, backgroundColor: soft };
  return <View style={{ flexDirection: 'row', gap: S.md, paddingVertical: S.sm }}>
    <Pressable onPress={onOpen} accessibilityRole="button" accessibilityLabel={l.name}><Pic uri={l.picture} size={64} /></Pressable>
    <View style={{ flex: 1, minWidth: 0 }}><Text onPress={onOpen} style={bold()}>{l.name}{l.variant ? `, ${l.variant}` : ''}</Text><Text style={T.small}>{l.qty > 1 ? $t('app.shop.each', '{p} each').replace('{p}', rupees(l.price)) : rupees(l.price)}</Text>
      {l.problem ? <Text accessibilityLiveRegion="polite" style={{ color: C.danger, fontSize: vfs(13), marginTop: 2 }}>{l.problem}</Text> : null}
      {l.group ? <View style={{ flexDirection: 'row', marginTop: 6, gap: S.sm }}><Text style={[T.small, { flex: 1 }]}>{$t('app.shop.from_list', '{n} from the list of your chat').replace('{n}', String(l.qty))}</Text><Text style={bold()}>{inr(l.price * l.qty)}</Text></View> : <View style={{ flexDirection: 'row', alignItems: 'center', gap: S.sm, marginTop: 6 }}>
        <Pressable disabled={busy} onPress={() => onQty(less)} accessibilityRole="button" accessibilityLabel={less === 0 ? $t('app.shop.take_out', 'Take out') : $t('app.shop.one_less', 'One less')} style={b}>{less === 0 ? <Icon name="trash" size={17} color={C.violet} /> : <Text style={{ color: C.violet, fontSize: vfs(20), fontWeight: '700' }}>−</Text>}</Pressable>
        <Text accessibilityLabel={$t('app.shop.qty_n', '{n} in the cart').replace('{n}', String(l.qty))} style={[bold(), { minWidth: 24, textAlign: 'center' }]}>{l.qty}</Text>
        <Pressable disabled={busy || more <= l.qty} onPress={() => onQty(more)} accessibilityRole="button" accessibilityLabel={$t('app.shop.one_more', 'One more')} style={[b, more <= l.qty && { opacity: 0.4 }]}><Icon name="plus" size={17} color={C.violet} /></Pressable>
        <Text style={[bold(), { marginLeft: 'auto' }]}>{inr(l.price * l.qty)}</Text></View>}
      {onLater ? <View style={{ flexDirection: 'row', marginTop: 6 }}><Chip label={$t('app.shop.save_later', 'Save for later')} icon="clock" onPress={busy ? undefined : onLater} /></View> : null}</View></View>;
}

/** shopQuickCheckout (OFF): as last time, on one page. Shown only when the server says that all of it is still possible; the order itself is made the same way as always. */
function QuickCard({ d, busy, navigation }: { d: Cart; busy: boolean; navigation: any }) {
  const { d: q } = useLoad(() => shop.quick(), [d.mark]); if (!q?.ready || !q.payWay) return null;
  return <Card style={gap}><Text style={bold()}>{$t('app.shop.quick', 'As last time')}</Text><Text style={T.small}>{[...new Set(d.parts.map(p => p.ways.find(w => w.id === p.way)?.name))].filter(Boolean).join(', ')}{d.address && d.parts.some(p => p.way !== 'collect') ? `, ${d.address.label}, ${d.address.pin}` : ''}</Text>
    <Btn style={gap} icon="bolt" title={$t('app.shop.quick_go', 'Quick checkout')} disabled={busy} onPress={() => navigation.navigate('ShopCheckout', { pay: q.payWay })} /></Card>;
}
export function ShopCart({ navigation }: any) {
  const quickOn = useSwitch('shopQuickCheckout');
  const later = useSwitch('cartSaveLater'), wishes = usePart('wishes'), laterOn = later && wishes; const [laterN, laterRev] = useState(0);   // 26 Dec: Save for later (OFF)
  const { d, load, put, state } = useLoad(() => shop.cart().then(keepCart), []); const { toast, show } = useToast(); const [busy, setBusy] = useState(false); const [code, setCode] = useState(''); const offers = usePart('offers'), points = usePart('rewards');
  const run = async (fn: () => Promise<Cart>) => { if (busy) return; setBusy(true); try { put(keepCart(await fn())); } catch (e) { show(failed(e), 'err'); } finally { setBusy(false); } };
  const stop = d ? cartStop(d) : null;
  return <ShopPage bar onRefresh={load} toast={toast}><Header title={$t("app.screens.shop.Buy.my_cart", "My cart")} sub={d && d.parts.length > 1 ? $t('app.shop.n_shops', '{n} shops, one payment').replace('{n}', String(d.parts.length)) : undefined} />{state}
    {d && stop === 'empty' ? <><LoadState empty={stopText(d)} /><Btn title={$t("app.screens.shop.Buy.look_around", "Look around")} onPress={() => navigation.navigate('ShopHome')} /></> : null}
    {d && stop !== 'empty' ? <>
      {d.parts.map(p => <View key={p.store.id}><Text style={head()}>{p.store.name}</Text><Card style={{ paddingVertical: vsp(4) }}>{p.lines.map(l => <LineRow key={l.id} l={l} busy={busy} onOpen={() => navigation.push('ShopProduct', { id: l.productId })} onQty={n => run(() => putLine(l.productId, l.variantId, n))} onLater={laterOn && !l.group ? () => run(async () => { await shop.wish(l.productId, true); LATER_VARIANT.set(l.productId, l.variantId); const c = await putLine(l.productId, l.variantId, 0); laterRev(n => n + 1); return c; }) : undefined} />)}</Card><PartNote p={p} /><KitchenNote p={p} /><StreetNote p={p} /></View>)}
      {d.group ? <Card style={gap}><Row icon="users" title={$t('app.shop.group_in', 'The list of your chat is in this cart')} sub={$t('app.shop.group_sub', 'You pay for all of it. Share the cost in the chat afterwards.')} onPress={() => navigation.navigate('OwnTogether', { convId: d.group!.chat })} /><Btn small kind="ghost" style={{ alignSelf: 'flex-start' }} title={$t('app.shop.group_out', 'Take the list out')} disabled={busy} onPress={() => run(() => shop.groupOut())} /></Card> : null}
      <ForgotSomething parts={d.parts} busy={busy} navigation={navigation} onAdd={(id, variantId) => run(() => putLine(id, variantId, 1))} />
      {offers ? <Card style={gap}>{d.offer ? <Row icon="gift" title={$t('app.shop.offer_used', 'Offer {c}').replace('{c}', d.offer)} right={<Chip label={$t("app.screens.shop.Buy.take_off", "Take off")} onPress={() => run(() => shop.setCart({ offer: null }))} />} sub={d.offerWhy} /> : <FieldRow><View style={{ flex: 1 }}><Field label={$t("app.screens.shop.Buy.offer_code_optional", "Offer code (optional)")} value={code} autoCapitalize="characters" maxLength={24} onChangeText={setCode} /></View><Btn small title={$t("app.screens.shop.Buy.use", "Use")} disabled={busy || !code.trim()} onPress={() => run(async () => { const c = await shop.setCart({ offer: code.trim() }); setCode(''); return c; })} /></FieldRow>}</Card> : null}
      {points && d.points && d.points.have > 0 ? <Card style={gap}><ToggleRow label={$t('app.shop.use_points', 'Use my {n} points').replace('{n}', String(d.points.have))} value={d.points.use} onChange={usePoints => run(() => shop.setCart({ usePoints }))} />{d.points.worth > 0 ? <Text style={T.small}>{$t('app.shop.points_worth', 'Worth {p} on this order').replace('{p}', inr(d.points.worth))}</Text> : null}</Card> : null}
      <ShopDoor kind="cartBeat" navigation={navigation} />
      <View style={gap}><Costs costs={d.costs} total={d.total} gst={d.gstIncluded} split={d.gst} /></View>
      {stop ? <Text accessibilityLiveRegion="polite" style={{ color: C.danger, ...gap }}>{stopText(d)}</Text> : null}
      {quickOn && !stop && d.mark ? <QuickCard d={d} busy={busy} navigation={navigation} /> : null}
      <Btn style={gap} title={$t("app.screens.shop.Buy.continue", "Continue")} disabled={busy || !!stop} onPress={() => navigation.navigate('ShopCheckout')} /></> : null}
    {laterOn && d ? <SavedForLater rev={laterN} busy={busy} onMove={(id) => run(async () => { const c = await putLine(id, LATER_VARIANT.get(id) ?? null, 1); await shop.wish(id, false).catch(() => {}); LATER_VARIANT.delete(id); laterRev(n => n + 1); return c; })} onOpen={id => navigation.push('ShopProduct', { id })} /> : null}
  </ShopPage>;
}

/** 26 Dec (owner OK six gaps): items moved out of the cart wait in the saved list (the shop's own saved products), one tap back. */
const LATER_VARIANT = new Map<string, string | null>();
function SavedForLater({ rev, busy, onMove, onOpen }: { rev: number; busy: boolean; onMove: (id: string) => void; onOpen: (id: string) => void }) {
  const { d } = useLoad(() => shop.wishes(), [rev]);
  if (!d?.length) return null;
  return <View><Text style={head()}>{$t('app.shop.saved_later', 'Saved for later ({n})').replace('{n}', String(d.length))}</Text>
    <Card style={{ paddingVertical: vsp(4) }}>{d.map(p => <Row key={p.id} title={p.name} sub={p.price != null ? rupees(p.price) : undefined} onPress={() => onOpen(p.id)}
      right={<Chip label={$t('app.shop.move_cart', 'Move to cart')} onPress={busy || p.stock === 0 ? undefined : () => onMove(p.id)} />} />)}</Card></View>;
}

const NEW: Omit<Address, 'id'> = { label: '', name: '', phone: '', text: '', pin: '' };
function Addresses({ now, onPick, onErr }: { now: string | null; onPick: (id: string) => void; onErr: (m: string) => void }) {
  const { d, load, state } = useLoad(() => shop.addresses(), []); const reachOn = useSwitch('shopAddressReach'); const [reach, setReach] = useState<AddressReach[]>([]);      // shopAddressReach (OFF): each address says at once if the cart's stores deliver there
  useEffect(() => { if (reachOn && d) shop.reach().then(r => setReach(r.items)).catch(() => setReach([])); }, [reachOn, d]);
  const said = (id: string) => { const r = reach.find(x => x.id === id); return r ? reachWord(r.stores, $t) : null; }; const [f, setF] = useState<typeof NEW | null>(null); const [busy, setBusy] = useState(false);
  const pinOn = useSwitch('pinMove'); const [pinAsk, setPinAsk] = useState(false);      // pinMove (OFF): the exact door on the map, for the driver
  const ok = !!f && f.name.trim().length > 1 && validINPhone(f.phone) && f.text.trim().length > 5 && PIN.test(f.pin);
  const run = async (fn: () => Promise<unknown>) => { if (busy) return; setBusy(true); try { await fn(); } catch (e) { onErr(failed(e)); } finally { setBusy(false); } };
  const save = () => run(async () => { if (!f) return; const a = await shop.addAddress({ ...f, label: f.label.trim() || $t('app.shop.home_label', 'Home'), name: f.name.trim(), text: f.text.trim(), phone: `+91${inDigits(f.phone)}` }); setF(null); await load(); onPick(a.id); });
  return <Card style={gap}>{state}{d?.map(a => <Row key={a.id} icon={a.id === now ? 'check' : 'pin'} title={a.label} sub={`${a.name}, ${a.text}, ${a.pin}${said(a.id) ? `\n${said(a.id)!.text}` : ''}`} onPress={() => onPick(a.id)} right={a.id === now ? <Text style={{ color: linkInk(), fontWeight: '700' }}>{$t("app.screens.shop.Buy.chosen", "Chosen")}</Text> : <Chip label={$t("app.screens.shop.Buy.remove", "Remove")} onPress={() => run(async () => { await shop.dropAddress(a.id); await load(); })} />} />)}
    {f ? <View style={gap}><Field label={$t("app.screens.shop.Buy.name_for_this_address", "Name for this address")} placeholder={$t("app.screens.shop.Buy.home_work", "Home, Work")} value={f.label} maxLength={30} onChangeText={label => setF({ ...f, label })} /><Field label={$t("app.screens.shop.Buy.who_receives_it", "Who receives it")} value={f.name} maxLength={80} autoComplete="name" onChangeText={name => setF({ ...f, name })} />
      <PhoneField value={f.phone} onChange={phone => setF({ ...f, phone })} /><Field label={$t("app.screens.shop.Buy.house_street_town", "House, street, town")} value={f.text} maxLength={300} multiline onChangeText={text => setF({ ...f, text })} /><AddressHelp text={f.text} /><Field label={$t("app.screens.shop.Buy.pin_code", "PIN code")} value={f.pin} maxLength={6} keyboardType="number-pad" onChangeText={x => setF({ ...f, pin: x.replace(/\D/g, '') })} />
      {pinOn ? <Btn small kind="ghost" icon="pin" style={{ alignSelf: 'flex-start', marginBottom: S.sm }} title={f.lat != null ? $t("app.screens.shop.Buy.pin_set", "Pin is on the map. Change it") : $t("app.screens.shop.Buy.pin_put", "Put the pin on the map")} onPress={() => setPinAsk(true)} /> : null}
      {pinAsk ? <LocationPicker visible exact current={f.lat != null && f.lng != null ? { place: f.text.trim().slice(0, 80) || f.label || f.name, lat: f.lat, lng: f.lng, approximate: false } : null} onClose={() => setPinAsk(false)} onPick={p => { setPinAsk(false); setF({ ...f, lat: p?.lat ?? null, lng: p?.lng ?? null }); }} /> : null}
      <Text style={[T.small, { marginBottom: S.md }]}>{$t("app.screens.shop.Buy.only_the_shops_and_drivers_of_your_order", "Only the shops and drivers of your order see this, and only while they need it.")}</Text>
      <View style={wrap}><Btn small title={$t("app.screens.shop.Buy.save", "Save")} disabled={!ok || busy} onPress={save} /><Btn small kind="ghost" title={$t("app.screens.shop.Buy.cancel", "Cancel")} onPress={() => setF(null)} /></View></View>
      : d ? <Btn small kind="ghost" style={{ marginTop: S.sm, alignSelf: 'flex-start' }} title={$t("app.screens.shop.Buy.add_an_address", "Add an address")} onPress={() => setF(NEW)} /> : null}</Card>;
}

const changed = () => $t('app.shop.changed', 'Something changed. Look at the new total, then try again.');
const newKey = () => `o${Date.now().toString(36)}${Math.random().toString(36).slice(2, 12)}`;
export function ShopCheckout({ navigation, route }: any) {
  const fast: string | null = useSwitch('shopQuickCheckout') && route?.params?.pay ? String(route.params.pay) : null;      // shopQuickCheckout (OFF): straight to the last step, with everything it stands on shown there
  const { d, load, put, state } = useLoad(() => shop.cart().then(keepCart), []); const pays = useLoad(() => shop.payWays(), []); const { toast, show } = useToast(); const [busy, setBusy] = useState(false); const [list, setList] = useState(false); const [step, setStep] = useState<1 | 2>(fast ? 2 : 1);
  const [pay, setPay] = useState<string | null>(fast); const [ok, setOk] = useState(false); const key = useRef(newKey()); const held = useRef<string | null>(null); const canLater = useSwitch('shopLater'); const [later, setLater] = useState<number | null | undefined>(null); const [first] = useState(() => Math.ceil((Date.now() + 7_200_000) / 1_800_000) * 1_800_000); const slotsOn = useSwitch('shopSlots'), missOn = useSwitch('shopIfMissing'); const [miss, setMiss] = useState<'similar' | 'call' | 'remove' | null>(null); const [slots, setSlots] = useState<{ from: number; to: number; left?: number | null }[] | null>(null); const [allowed, setAllowed] = useState<string[]>([]);
  const reachOn = useSwitch('shopAddressReach'), feeMore = useSwitch('feeMore'); const plan = useSwitch('shopSlotPlan'), way = plan ? d?.parts[0]?.way ?? '' : '', [next, setNext] = useState<number | null>(null);      // shopSlotPlan (OFF): the slots of the chosen way, and the cart as it is at that time
  const reload = async () => { const by = feeMore && pay ? pay : undefined; if (plan && later) put(keepCart(await shop.cartAt(later, by))); else if (by) put(keepCart(await shop.cart(by))); else await load(); };
  const asked = useRef(false); useEffect(() => { if (!plan || (!later && !asked.current)) return; asked.current = !!later; setNext(null); reload().catch(e => show(failed(e), 'err')); }, [plan, later]);   // eslint-disable-line react-hooks/exhaustive-deps
  const [noSlots, setNoSlots] = useState<string | null>(null), [slotTry, setSlotTry] = useState(0);      // times that could not be read are not "no times"
  const sid = d?.parts[0]?.store.id; useEffect(() => { if (!(slotsOn || missOn) || !sid) return; setNoSlots(null); shop.slots(sid, way).then(r => { setSlots(r.slots); setAllowed(r.ifMissing); if (later !== null) { if (r.slots[0] && !(plan && r.slots.some(x => x.from === later))) setLater(r.slots[0].from); else if (plan && !r.slots.length) setLater(undefined); } }).catch(e => { setSlots(null); setNoSlots(failed(e)); }); }, [slotsOn, missOn, sid, way, later === null, slotTry]);   // eslint-disable-line react-hooks/exhaustive-deps
  const rules = useRef<{ name: string; after: boolean }[]>([]); const [done, setDone] = useState<Order & { pay?: Pay | null } | null>(null);
  const run = async (fn: () => Promise<Cart>) => { if (busy) return; setBusy(true); try { put(keepCart(await fn())); } catch (e) { show(failed(e), 'err'); } finally { setBusy(false); } };
  const cart = async (b: Parameters<typeof shop.setCart>[0]) => { const c = await shop.setCart(b); return plan && later ? shop.cartAt(later) : c; };
  const open = openPay(pays.d ?? []); const chosen = open.find(w => w.id === pay) ?? null; const noReturn = d?.parts.flatMap(p => p.noReturn) ?? []; const stop = d ? wayStop(d) : 'way'; const bad = d ? cartStop(d) : 'empty'; const marked = !!d?.mark;
  useEffect(() => { if (!pay && open.length === 1) setPay(open[0].id); }, [pays.d]);      // eslint-disable-line react-hooks/exhaustive-deps
  useEffect(() => { if (!feeMore || !pay) return; let on = true; (plan && later ? shop.cartAt(later, pay) : shop.cart(pay)).then(c => { if (on) put(keepCart(c)); }).catch(e => { if (on) show(failed(e), 'err'); }); return () => { on = false; }; }, [feeMore, pay]);      // eslint-disable-line react-hooks/exhaustive-deps -- a fee may depend on the way of paying
  // The key stays the same when the answer got lost, so trying again never makes a second order.
  // Paying online holds the products first (a few minutes) and uses the key the server gave; cash uses our own.
  const place = async () => { if (busy || !d || !chosen || stop || bad || !marked) return; setBusy(true);
    let mark = d.mark;
    try { if (chosen.id !== 'cash' && chosen.id !== 'gift' && held.current !== chosen.id) { const h = await shop.checkout(chosen.id); if (h.cart.mark !== d.mark) { put(keepCart(h.cart)); show(changed(), 'err'); return; } key.current = h.key; held.current = chosen.id; mark = h.cart.mark; }
      const via = useShop.getState().chat; const o = await shop.place({ payWay: chosen.id, key: key.current, mark, noReturnOk: ok, ...(canLater && later ? { laterAt: later } : null), ...(missOn && miss ? { ifMissing: miss } : null), ...(via && d.parts.some(p => p.store.id === via.store) ? { fromChat: via.conv } : null) }); key.current = newKey(); useShop.setState({ cart: 0, chat: null }); rules.current = d.parts.map(p => ({ name: p.store.name, after: !!p.cancelAfterYes })); setDone(o); }
    catch (e: any) { show(failed(e), 'err'); if (e?.status === 409) { key.current = newKey(); held.current = null; const c = e?.body?.detail?.cart as Cart | undefined; setNext(c?.nextSlot?.from ?? null); if (c) put(keepCart(c)); else await reload().catch(() => {}); } } finally { setBusy(false); } };
  if (done) return <Placed o={done} rules={rules.current} navigation={navigation} />;
  return <ShopPage onRefresh={load} toast={toast}><Header title={step === 1 ? $t('app.shop.where', 'Where and when') : $t('app.shop.how_pay', 'How to pay')} sub={d ? inr(d.total) : undefined} onBack={step === 2 ? () => setStep(1) : undefined} />{state}
    {d && bad === 'empty' ? <LoadState empty={stopText(d)} /> : null}
    {d && bad !== 'empty' && step === 1 ? <>
      <Card style={{ paddingVertical: vsp(4) }}><Row icon="pin" title={d.address ? d.address.label : $t('app.shop.no_address', 'No address yet')} sub={d.address ? `${d.address.name}, ${d.address.text}, ${d.address.pin}` : undefined} right={<Chip label={d.address ? $t('app.shop.change', 'Change') : $t('app.shop.add', 'Add')} active={list} onPress={() => setList(x => !x)} />} />
        {reachOn && d.address && reachWord(d.parts.map(p => ({ name: p.store.name, reach: p.reach ?? null })), $t) ? <Text accessibilityLiveRegion="polite" style={[T.small, { paddingVertical: S.xs, color: reachWord(d.parts.map(p => ({ name: p.store.name, reach: p.reach ?? null })), $t)!.bad ? C.danger : C.ink }]}>{reachWord(d.parts.map(p => ({ name: p.store.name, reach: p.reach ?? null })), $t)!.text}</Text> : null}
        <ToggleRow label={$t("app.screens.shop.Buy.call_me_on_arrival", "Call me on arrival")} value={d.callOnArrival} onChange={callOnArrival => run(() => cart({ callOnArrival }))} /></Card>
      {list || !d.address ? <Addresses now={d.address?.id ?? null} onErr={m => show(m, 'err')} onPick={addressId => { setList(false); run(() => cart({ addressId })); }} /> : null}
      {d.parts.map(p => <View key={p.store.id}><Text style={head()}>{p.store.name}</Text><Card style={{ paddingVertical: vsp(4) }}>{p.ways.map(w => <Row key={w.id} icon={w.id === p.way ? 'check' : w.id === 'collect' ? 'shop' : w.id === 'quick' ? 'bolt' : 'send'} title={w.name} tint={w.open ? C.violet : C.inkSoft} sub={w.open ? w.note ?? undefined : w.why ?? $t('app.shop.way_shut', 'Not possible now')} onPress={w.open && !busy ? () => run(() => cart({ ways: { [p.store.id]: w.id } })) : undefined} right={<Text style={{ color: linkInk(), fontWeight: '700' }}>{!w.open || w.fee === null ? '' : w.fee === 0 ? $t('app.shop.free', 'Free') : inr(w.fee)}</Text>} />)}
        {!p.ways.length ? <Text style={[T.small, { paddingVertical: S.sm }]}>{$t("app.screens.shop.Buy.this_shop_can_t_reach_this_address", "This shop can’t reach this address.")}</Text> : null}</Card><KitchenNote p={p} later={later} /><StreetNote p={p} /><CarryHelp p={p} navigation={navigation} bring={(w => (w && !busy ? () => run(() => cart({ ways: { [p.store.id]: w.id } })) : undefined))(p.ways.find(x => x.open && x.id !== 'collect'))} /></View>)}
      {canLater ? <Card style={gap}><ToggleRow label={$t('app.shop.later', 'Order for later')} value={later !== null} onChange={v => setLater(v ? first : null)} />{later !== null ? slotsOn ? noSlots ? <LoadState err={noSlots} onRetry={() => setSlotTry(n => n + 1)} /> : <SlotPick collect={way === 'collect'} slots={slots} at={later} onPick={setLater} />: <When from={first} future onChange={setLater} /> : null}</Card> : null}
      {missOn && allowed.length ? <Card style={gap}><Text style={head()}>{$t('app.shop.if_missing', 'If something is missing')}</Text><View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: S.xs }}>{([['similar', $t('app.shop.miss_similar', 'Similar')], ['call', $t('app.shop.miss_call', 'Call me')], ['remove', $t('app.shop.miss_remove', 'Leave it out')]] as const).filter(([k]) => allowed.includes(k)).map(([k, l]) => <View key={k} style={{ flexGrow: 1 }}><Chip label={l} active={miss === k} onPress={() => setMiss(m => m === k ? null : k)} /></View>)}</View></Card> : null}
      <Text style={[T.small, gap]}>{$t("app.screens.shop.Buy.delivery_times_are_what_the_shop_expects", "Delivery times are what the shop expects, not a promise.")}</Text>
      <Btn style={gap} title={stop === 'address' ? $t('app.shop.need_address', 'Add an address first') : stop === 'way' ? $t('app.shop.need_way', 'Choose how it comes') : $t('app.shop.continue', 'Continue')} disabled={busy || !!stop || !!bad || !marked || later === undefined} onPress={() => setStep(2)} /></> : null}
    {d && bad !== 'empty' && step === 2 ? <>
      {fast ? <Card style={{ paddingVertical: vsp(4) }}>{d.address && d.parts.some(p => p.way !== 'collect') ? <Row icon="pin" title={d.address.label} sub={`${d.address.name}, ${d.address.text}, ${d.address.pin}`} /> : null}{d.parts.map(p => { const w = p.ways.find(x => x.id === p.way); return <Row key={p.store.id} icon={p.way === 'collect' ? 'shop' : 'send'} title={p.store.name} sub={[w?.name, w?.note].filter(Boolean).join(', ')} />; })}<Btn small kind="ghost" style={{ alignSelf: 'flex-start' }} title={$t('app.shop.change', 'Change')} onPress={() => setStep(1)} /></Card> : null}
      {pays.state}{pays.d?.length ? <Card style={{ paddingVertical: vsp(4) }}>{pays.d.map(w => <Row key={w.id} icon={w.id === pay && w.open ? 'check' : 'wallet'} tint={w.open ? C.violet : C.inkSoft} title={w.name} sub={w.open ? w.note ?? undefined : w.why ?? $t('app.shop.pay_shut', 'Not open yet')} onPress={w.open ? () => setPay(w.id) : undefined} right={w.open ? <Text style={{ color: linkInk(), fontWeight: '700' }}>{w.id === pay ? $t('app.shop.chosen', 'Chosen') : $t('app.shop.choose', 'Choose')}</Text> : <View />} />)}</Card> : null}
      {pays.d && !open.length ? <Text style={[{ color: C.ink }, gap]}>{$t("app.screens.shop.Buy.no_way_to_pay_is_open_for_this_order_yet", "No way to pay is open for this order yet. Your cart stays as it is.")}</Text> : null}
      <View style={gap}><Costs costs={d.costs} total={d.total} gst={d.gstIncluded} split={d.gst} /></View>
      {noReturn.length ? <Card style={gap}><Text style={bold()}>{$t("app.screens.shop.Buy.can_t_be_sent_back", "Can’t be sent back")}</Text><Text style={[T.small, { marginVertical: 4 }]}>{noReturn.join(', ')}</Text><Text style={T.small}>{$t("app.screens.shop.Buy.damaged_wrong_missing_or_not_fresh_you_s", "Damaged, wrong, missing or not fresh: you still get your money back or a new one.")}</Text><ToggleRow label={$t("app.screens.shop.Buy.i_understand", "I understand")} value={ok} onChange={setOk} /></Card> : null}
      {pay !== 'cash' ? d.parts.map(p => { const r = later ? p.cancelLater : p.cancel; return r ? <Card key={`c${p.store.id}`} style={gap}><Text style={bold()}>{$t('app.cancel.title', 'If you cancel')}{d.parts.length > 1 ? `: ${p.store.name}` : ''}</Text><Text style={T.small}>{cancelWords(r, $t)}</Text></Card> : null; }) : null}
      <Text style={[T.small, gap]}>{pay !== 'cash' && d.parts.some(p => (later ? p.cancelLater : p.cancel)) ? '' : freeWords(d.parts.map(p => ({ name: p.store.name, after: !!p.cancelAfterYes })), $t) + ' '}{$t('app.shop.card_note', 'LoopVib never keeps your card number.')}</Text>
      {next ? <Card style={gap}><Text accessibilityLiveRegion="polite" style={T.body}>{$t('app.shop.next_free', 'Next free time: {t}').replace('{t}', dateTime(next, { weekday: 'short', day: 'numeric', month: 'short', hour: 'numeric', minute: '2-digit' }))}</Text>{canLater ? <Btn small style={{ marginTop: S.sm, alignSelf: 'flex-start' }} title={$t('app.shop.take_next', 'Take this time')} disabled={busy} onPress={() => setLater(next)} /> : null}</Card> : null}
      <Btn style={gap} title={busy ? $t('app.shop.placing', 'Placing the order…') : !chosen && open.length ? $t('app.shop.choose_pay', 'Choose how to pay') : chosen && chosen.id !== 'cash' ? $t('app.shop.pay_amount', 'Pay {p}').replace('{p}', inr(d.total)) : $t('app.shop.place', 'Place the order')} disabled={busy || !chosen || !!stop || !!bad || !marked || (noReturn.length > 0 && !ok)} onPress={place} /></> : null}
  </ShopPage>;
}

function Placed({ o, rules, navigation }: { o: Order & { pay?: Pay | null }; rules: { name: string; after: boolean }[]; navigation: any }) {
  const { toast: payToast, show: tellPay } = useToast();
  const link = o.pay?.payUrl, toPay = !!(link || o.pay?.orderId); const [open, setOpen] = useState(!!link);      // the shop is told only when the payment is confirmed
  return <ShopPage><Header title={toPay ? $t('app.shop.pay_now', 'Pay for your order') : $t("app.screens.shop.Buy.order_placed", "Order placed")} sub={$t('app.shop.number', 'Number {n}').replace('{n}', o.number)} onBack={() => navigation.navigate('ShopHome')} />
    <Card style={{ paddingVertical: vsp(4) }}>{o.parts.map(p => <Row key={p.id} icon="clock" title={p.store.name} sub={p.reach ?? undefined} right={<Text style={{ color: linkInk(), fontWeight: '700' }}>{$t("app.screens.shop.Buy.waiting", "Waiting")}</Text>} />)}</Card>
    <View style={gap}><Costs costs={o.costs} total={o.total} /></View>
    {o.payWay === 'seller_upi' ? <View style={gap}><SellerPay orderId={o.id} show={tellPay} /></View> : null}
    {toPay ? <><Text style={[T.small, gap]}>{$t('app.shop.pay_note', 'The shops are told when your payment is confirmed. Your products are kept for you for a few minutes.')}</Text><Btn style={gap} title={$t('app.shop.pay_amount', 'Pay {p}').replace('{p}', inr(o.total))} onPress={() => (link ? setOpen(true) : openPaymentResult(o.pay!.orderId!))} /><PaySheet order={open && link ? { ...o.pay!, payUrl: link, amount: o.total } : null} title={o.number} onClose={() => setOpen(false)} /></> : <Text style={[T.small, gap]}>{$t('app.shop.shops_told', 'The shops have been told.')} {freeWords(rules, $t)}</Text>}
    <Btn style={gap} title={$t("app.screens.shop.Buy.see_my_order", "See my order")} onPress={() => navigation.replace('ShopOrder', { id: o.id })} /><Btn style={gap} kind="ghost" title={$t("app.screens.shop.Buy.keep_shopping", "Keep shopping")} onPress={() => navigation.navigate('ShopHome')} />{payToast}</ShopPage>;
}

// Delivery slots: a row of days, then the times of that day in a compact grid (owner 19 Dec, grocery).
const hm = (t: number) => clockTime(new Date(t));
const dayOf = (t: number) => { const d = new Date(t); d.setHours(0, 0, 0, 0); return d.getTime(); };
function SlotPick({ slots, collect, at, onPick }: { collect: boolean; slots: { from: number; to: number; left?: number | null }[] | null; at: number | null | undefined; onPick: (t: number) => void }) {
  const days = [...new Set((slots ?? []).map(x => dayOf(x.from)))]; const [day, setDay] = useState<number | null>(null); const d = day ?? (at ? dayOf(at) : days[0]);
  if (slots === null) return null;
  if (!slots.length) return <Text style={T.small}>{collect ? $t('app.shop.no_times', 'No times are free now.') : $t('app.shop.no_slots', 'No delivery slots are open now.')}</Text>;
  const today = dayOf(Date.now()), name = (t: number) => t === today ? $t('app.shop.today', 'Today') : t === today + 86_400_000 ? $t('app.shop.tomorrow', 'Tomorrow') : new Date(t).toLocaleDateString('en-IN', { weekday: 'short', day: 'numeric' });
  return <View style={{ gap: S.sm }}>
    <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: S.xs }}>{days.map(t => <Chip key={t} label={name(t)} active={t === d} onPress={() => setDay(t)} />)}</View>
    <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: S.xs }}>{slots.filter(x => dayOf(x.from) === d).map(x => <Pressable hitSlop={{ top: 6, bottom: 6, left: 4, right: 4 }} key={x.from} accessibilityRole="button" accessibilityState={{ selected: at === x.from }} onPress={() => onPick(x.from)} style={{ width: '31.5%', paddingVertical: vsp(8), borderRadius: 12, alignItems: 'center', backgroundColor: at === x.from ? C.violet : C.violetSoft }}><Text style={{ fontSize: vfs(12), fontWeight: '700', color: at === x.from ? '#fff' : C.ink }}>{hm(x.from)}</Text>{x.left != null ? <Text style={{ fontSize: vfs(11), color: at === x.from ? '#fff' : C.inkSoft }}>{$t('app.shop.places_left', '{n} left').replace('{n}', String(x.left))}</Text> : null}</Pressable>)}</View>
  </View>;
}
