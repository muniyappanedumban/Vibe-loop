import { StarsDoor } from './StoreRatings';
import { StoreGrowth, StoreOwnerMore } from './MoreParts';
import { StoreOwnerMoney } from './BizMoney';
// One store, every day: today, its orders, one order (server: routes_shop_store.py, /today in shop_store_tools.py).
import { CounterInbox } from './NextShop';
import React, { useEffect, useState } from 'react';
import { AppState, Image, Linking, Platform, Pressable, Text, View } from 'react-native';
import { Btn, Card, Chip, Field, KeptReset, LoadState, Row, Section, ToggleRow, useToast } from '../components/UI';
import { useKept } from '../lib/recovery';
import { online } from '../lib/api';
import { ShopBanners } from './Banners';
import { t as $t, useSwitch } from '../lib/config';
import { inr, dateTime } from '../lib/locale';
import { addressLink } from '../lib/raji';
import { C, R, S, T } from '../theme/tokens';
import { showUrl } from '../lib/showUrl';
import { ReturnStep } from './StoreSupply';
import { keep, type SetupLine } from './storeApi';
import { StockAhead } from '../engines/Ahead';
import { LineMissing } from './Missing';
import { StorePackets } from './Packets';
import { LineWeigh } from './Gap20';
import { SERVICE, STATE, WAY } from './StoreOpen';
import { hasPage, goTo, Frame, Num, Pic, Wait, failed, photosUp, doorTo, useDoors, useLoad, useStore, wrap } from './storeKit';
import { PART_WORD, STEP_OF, newKey, sees, steps, working } from './storeRules';
import type { PartState, StoreOrder } from './storeTypes';
import { OrderNumber, OrderTimes } from '../components/OrderTimes';
import { timeNames } from './timeNames';
import { StoreDriver } from './StoreDriver';
import { CameFromLine } from './StoreFrom';
import { DoorTiles, OpenTop, OrderLine, TodayOrders } from './StoreTop';
import { HomeBookings, HomeStars } from './StorePlace';
import { TrialRows } from './StoreTrial';
import { PaperFiles, billOf } from './PaperFiles';

const K = 'app.shop.store.';

const when = (t: number) => dateTime(new Date(t), { day: 'numeric', month: 'short', hour: 'numeric', minute: '2-digit' });
const PW = (s: PartState) => $t(K + 'ps_' + s, PART_WORD[s]);

export function ShopStoreHome({ navigation, route }: any) {
  const id = String(route?.params?.id ?? ''); const { store, err, load, set } = useStore(id); const t = useLoad(id ? () => keep.today(id) : null, [id]); const { toast, show } = useToast(), [busy, setBusy] = useState(false); const guides = useSwitch('shopGuides'), hygiene = useSwitch('shopHygiene'), setupOn = useSwitch('shopSetupList'); const look = useSwitch('loopLook'), doors = useDoors(store), d = t.v, n = (x?: number) => String(x ?? 0);
  const flip = async (open: boolean) => { if (!store || busy) return; setBusy(true); try { set(open ? await keep.open(id) : await keep.pause(id)); } catch (e) { show(failed(e), 'err'); } finally { setBusy(false); } };
  const go = (to: string, p?: object) => () => navigation.navigate(to, { id, ...p }); const on = store ? store.state === 'open' && !(store.pausedUntil && store.pausedUntil > Date.now()) : false;
  const pages = !store ? [] : [...doors.map(x => ({ key: x.to, icon: x.icon, name: x.name, sub: x.to === 'ShopStoreProducts' && d?.products ? $t(K + 'n_live', '{n} live').replace('{n}', n(d.products.live)) : undefined, onPress: () => navigation.navigate(x.to, doorTo(x.to, id)) })),
    ...(store.state === 'open' ? [{ key: 'see', icon: 'eye' as const, name: $t(K + 'as_people', 'See it as people do'), sub: undefined, onPress: go('ShopStorePage') }] : []), ...(guides ? [{ key: 'guides', icon: 'play' as const, name: $t(K + 'guides', 'Guides'), sub: undefined, onPress: () => navigation.navigate('ShopGuides', { side: 'store', store: id }) }] : []),
    ...(hygiene ? [{ key: 'hygiene', icon: 'check' as const, name: $t(K + 'hygiene', 'Kitchen check'), sub: undefined, onPress: go('ShopHygiene') }] : []), { key: 'help', icon: 'bulb' as const, name: $t(K + 'help', 'Help'), sub: undefined, onPress: () => navigation.navigate('ShopHelp', { from: 'store', id }) }];
  return <View style={{ flex: 1 }}><Frame id={id} page="ShopStoreHome" store={store} title={store?.name ?? $t(K + 'my_store', 'My store')} sub={store ? [STATE(store.state, store.open), store.open && store.until ? store.until === '24:00' ? $t(K + 'until_midnight', 'until midnight') : $t(K + 'until', 'until {t}').replace('{t}', store.until) : ''].filter(Boolean).join(' ') : undefined}>
    <Wait v={store} err={err} load={load} />
    {store ? <>
      {working(store) ? null : <TrialRows navigation={navigation} only={store.id} />}
      {store.state === 'waiting' ? <Card style={{ marginBottom: S.md }}><Text style={T.h3}>{$t(K + 'checking', 'We are checking your store')}</Text><Text style={T.small}>{$t(K + 'checking_note', 'You get a message with the answer. You can add products now.')}</Text></Card> : null}
      {store.reason && (store.state === 'blocked' || store.state === 'refused') ? <Card style={{ marginBottom: S.md }}><Text style={T.h3}>{STATE(store.state)}</Text><Text style={T.body}>{store.reason}</Text>{store.state === 'refused' ? <Btn small style={{ marginTop: S.sm, alignSelf: 'flex-start' }} title={$t(K + 'put_right', 'Put it right')} onPress={go('ShopStoreOpen')} /> : null}</Card> : null}
      {look && working(store) ? <OpenTop store={store} on={on} busy={busy} flip={['owner', 'manager'].includes(store.role) ? flip : undefined} /> : null}
      {!look && working(store) && ['owner', 'manager'].includes(store.role) ? <Card style={{ marginBottom: S.md }}><ToggleRow value={on} onChange={flip} label={$t(K + 'taking', 'Taking orders')} /><Text style={T.small}>{on ? store.open ? $t(K + 'taking_yes', 'People can order now.') : $t(K + 'taking_shut', 'Outside your opening hours. People see when you open.') : $t(K + 'taking_no', 'No new orders. The ones you have go on.')}</Text></Card> : null}
      {working(store) ? <ShopBanners page="desk" /> : null}
      {setupOn && working(store) && ['owner', 'manager'].includes(store.role) ? <SetupList id={id} navigation={navigation} /> : null}
      {look && working(store) && sees(store.role, 'orders') ? <TodayOrders id={id} navigation={navigation} show={show} onDone={t.load} /> : null}
      <Wait v={d} err={t.err} load={t.load} />
      {d ? <><View style={wrap}>{d.sold != null ? <Num big={inr(d.sold)} small={$t(K + 'sold_today', 'sold today')} onPress={go('ShopStoreMoney')} /> : null}{d.orders != null ? <Num big={n(d.orders)} small={d.orders === 1 ? $t(K + 'order_today', 'order today') : $t(K + 'orders_today', 'orders today')} onPress={go('ShopStoreOrders')} /> : null}
        {d.toPack != null ? <Num big={n(d.toPack)} small={$t(K + 'to_pack', 'to pack')} onPress={go('ShopStoreOrders', { state: 'accepted' })} /> : null}{d.ready != null ? <Num big={n(d.ready)} small={$t(K + 'n_ready', 'ready')} onPress={go('ShopStoreOrders', { state: 'packed' })} /> : null}<HomeStars d={d} go={go('ShopStorePage')} /></View>
        {d.booking ? <Card style={{ marginTop: S.md }}><Row icon="calendar" title={d.booking.today === 1 ? $t(K + 'book_one', '1 booking today') : $t(K + 'book_n', '{n} bookings today').replace('{n}', n(d.booking.today))} sub={[d.booking.next ? $t(K + 'book_next', 'Next: {t}').replace('{t}', when(d.booking.next.at)) : '', d.booking.free ? $t(K + 'book_free', 'Next free time: {t}').replace('{t}', when(d.booking.free)) : ''].filter(Boolean).join(', ') || undefined} onPress={go('ShopStoreBookDays')} />{d.booking.ask ? <Row icon="bell" title={$t(K + 'book_ask', 'Bookings that wait for your yes: {n}').replace('{n}', n(d.booking.ask))} onPress={() => navigation.navigate('ShopBookings', { storeId: id })} /> : null}</Card> : <HomeBookings d={d} go={() => navigation.navigate('ShopBookings', { side: 'store', storeId: id })} />}
        {d.new || d.problems || d.cameBack || d.low?.length ? <Card style={{ marginTop: S.md }}>{d.new ? <Row icon="bell" title={d.new === 1 ? $t(K + 'one_new', '1 new order') : $t(K + 'n_new', '{n} new orders').replace('{n}', n(d.new))} sub={$t(K + 'answer_soon', 'Say yes or no soon')} onPress={go('ShopStoreOrders', { state: 'placed' })} /> : null}
          {d.problems ? <Row icon="flag" title={$t(K + 'n_problems', 'Problems reported: {n}').replace('{n}', n(d.problems))} onPress={go('ShopStoreOrders', { state: 'problem' })} /> : null}{d.cameBack ? <Row icon="undo" title={$t(K + 'n_back', 'Came back: {n}').replace('{n}', n(d.cameBack))} onPress={go('ShopStoreOrders', { state: 'came_back' })} /> : null}
          {d.low?.map(l => <Row key={l.productId + l.variantId} icon="layers" title={l.name} sub={l.left > 0 ? $t(K + 'left', '{n} left').replace('{n}', n(l.left)) : $t(K + 'none_left', 'None left')} onPress={go('ShopStoreStock', { low: true })} />)}</Card> : null}</> : null}
      {['owner', 'manager', 'stock'].includes(store.role) ? <StockAhead id={id} onPick={q => navigation.navigate('ShopStoreStock', { id, q })} /> : null}
      <StarsDoor id={id} name={store.name} navigation={navigation} />
      <Section title={$t(K + 'run', 'Run my store')}>{look ? <DoorTiles items={pages} /> : <Card>{pages.map(x => <Row key={x.key} icon={x.icon} title={x.name} sub={x.sub} onPress={x.onPress} />)}</Card>}</Section></> : null}
  </Frame>{toast}</View>;
}

/** shopSetupList (OFF): what is still missing after opening, each line from the store's own data; a tap opens the page where it is set. Gone when all is done. */
const SETUP = (x: SetupLine): [string, string] => (({ look: [$t(K + 'su_look', 'Photo and name'), $t(K + 'su_look_n', 'People find a store with a picture first')], hours: [$t(K + 'su_hours', 'Opening hours'), $t(K + 'su_hours_n', 'People see when you are open')], area: [$t(K + 'su_area', 'Delivery area'), $t(K + 'su_area_n', 'How far Quick goes, or which PIN codes')], items: [$t(K + 'su_items', 'First products'), x.waiting ? $t(K + 'su_items_w', 'Being checked. They show once they are live') : $t(K + 'su_items_n', 'Add what you sell')], payout: [$t(K + 'su_pay', 'Payout details'), x.again ? $t(K + 'su_pay_again', 'Look again: something was not right') : x.waiting ? $t(K + 'su_pay_w', 'Being checked') : $t(K + 'su_pay_n', 'Your bank or UPI, to get your money')] } as Record<string, [string, string]>)[x.key] ?? [x.key, '']);
function SetupList({ id, navigation }: { id: string; navigation: any }) {
  const l = useLoad(() => keep.setup(id), [id]); useEffect(() => navigation.addListener?.('focus', l.load), [l.load]);      // eslint-disable-line react-hooks/exhaustive-deps
  const v = l.v; if (!v || v.done >= v.of) return null;      // nothing missing, nothing shown; an error leaves the page as it was
  return <Card style={{ marginBottom: S.md }}><Text style={T.h3}>{$t(K + 'su_title', 'Finish setting up')}</Text><Text style={T.small}>{$t(K + 'su_count', '{a} of {b} done').replace('{a}', String(v.done)).replace('{b}', String(v.of))}</Text>
    <View style={{ height: 6, borderRadius: 3, backgroundColor: C.line, marginVertical: S.sm, overflow: 'hidden' }}><View style={{ height: 6, width: `${Math.round((v.done / Math.max(1, v.of)) * 100)}%`, backgroundColor: C.violet }} /></View>
    {v.items.map(x => <Row key={x.key} icon={x.done ? 'check' : 'plus'} title={SETUP(x)[0]} sub={x.done ? $t(K + 'su_done', 'Done') : SETUP(x)[1]} tint={x.done ? C.inkSoft : C.violet} onPress={x.done ? undefined : () => navigation.navigate(x.to, x.to === 'PayoutDetails' ? undefined : { id })} />)}</Card>;
}

const TABS: (PartState | '' | 'problem')[] = ['', 'placed', 'accepted', 'packed', 'picked_up', 'problem', 'delivered', 'came_back', 'cancelled'];
export function ShopStoreOrders({ navigation, route }: any) {
  const id = String(route?.params?.id ?? ''), { store } = useStore(id); const kv = useKept(route?.params?.state != null || !id ? null : `ShopStoreOrders.${id}`, { tab: String(route?.params?.state ?? ''), q: '' }), tab = kv.view.tab, q = kv.view.q, setTab = (t: string) => kv.set({ tab: t }), setQ = (x: string) => kv.set({ q: x }); const [ask, setAsk] = useState(''), [more, setMore] = useState<StoreOrder[]>([]), [next, setNext] = useState<string | null>(null);
  useEffect(() => { const t = setTimeout(() => setAsk(q), 350); return () => clearTimeout(t); }, [q]); useEffect(() => { if (route?.params?.state != null) setTab(route.params.state); }, [route?.params?.state]);
  const l = useLoad(id ? () => keep.orders(id, tab, ask) : null, [id, tab, ask]); useEffect(() => { setMore([]); setNext(l.v?.next ?? null); }, [l.v]);
  useEffect(() => { const t = setInterval(l.load, 30000); const f = navigation.addListener?.('focus', l.load); return () => { clearInterval(t); f?.(); }; }, [l.load]);
  const items = [...(l.v?.items ?? []), ...more], c = l.v?.counts ?? {}; const { toast, show } = useToast(), look = useSwitch('loopLook');
  return <><Frame id={id} page="ShopStoreOrders" store={store} title={$t(K + 'orders', 'Orders')} keep={route?.params?.state != null || !id ? undefined : `ShopStoreOrders.${id}`}>
    <CounterInbox id={id} navigation={navigation} show={show} />
    <StoreOwnerMore id={id} show={show} />
    <StoreOwnerMoney id={id} show={show} />
    <StoreGrowth id={id} show={show} />
    <Field label={$t(K + 'find_order', 'Find an order')} value={q} onChangeText={setQ} placeholder={$t(K + 'find_order_ph', 'Number or product')} /><KeptReset show={kv.changed} onPress={kv.reset} />
    <View style={[wrap, { marginVertical: S.md }]}>{TABS.filter(t => !t || t === 'problem' || c[t] || t === tab || ['placed', 'accepted', 'packed'].includes(t)).map(t => <Chip key={t || 'all'} label={(t === '' ? $t(K + 'all', 'All') : t === 'problem' ? $t(K + 'problems', 'Problems') : PW(t)) + (t && c[t] ? ` ${c[t]}` : '')} active={tab === t} onPress={() => setTab(t)} />)}</View>
    <LoadState loading={!l.v && !l.err} err={l.err} onRetry={l.load} offline={!online()} empty={l.v && !items.length ? $t(K + 'no_orders', 'No orders here.') : null} />
    {items.map(o => <OrderLine key={o.id} o={o} look={look} onPress={() => navigation.navigate('ShopStoreOrder', { id, part: o.id })} />)}
    {next ? <Chip label={$t(K + 'more', 'Show more')} onPress={() => keep.orders(id, tab, ask, next).then(r => { setMore(x => [...x, ...r.items]); setNext(r.next); }).catch(() => {})} /> : null}
  </Frame>{toast}</>;
}

export function ShopStoreOrder({ navigation, route }: any) {
  const id = String(route?.params?.id ?? ''), part = String(route?.params?.part ?? ''), { store } = useStore(id); const l = useLoad(id && part ? () => keep.order(id, part) : null, [id, part]); const { toast, show } = useToast(); const o = l.v; const cancelAsk = useSwitch('shopCancelAsk'); const [caWhy, setCaWhy] = useState('');
  const [busy, setBusy] = useState(false), [ask, setAsk] = useState<PartState | null>(null), [why, setWhy] = useState(''), [code, setCode] = useState(''), [pics, setPics] = useState<string[]>([]), [key, setKey] = useState(newKey), [words, setWords] = useState<Record<string, string>>({});
  const run = async (f: () => Promise<void>) => { if (busy) return; setBusy(true); try { await f(); } catch (e) { show(failed(e), 'err'); } finally { setBusy(false); } };
  const take = (n = 4) => run(async () => { const x = await photosUp('camera', 1); if (x.length) setPics(p => [...p, ...x].slice(0, n)); });
  const go = (to: PartState) => run(async () => { const x = await keep.step(id, part, STEP_OF[to]!, { key, ...(why.trim() ? { why: why.trim() } : {}), ...(code ? { code } : {}), ...(pics.length ? { media: pics } : {}) }); l.set(x); setAsk(null); setWhy(''); setCode(''); setPics([]); setKey(newKey()); show(PW(x.state)); });
  const press = async (s: ReturnType<typeof steps>[number]) => { if (s.asks || s.kind === 'no') { setPics([]); setWhy(''); setCode(''); setAsk(s.to); } else await go(s.to); };
  const answer = (pid: string, agree: boolean) => run(async () => { l.set(await keep.answer(id, part, pid, { text: words[pid]?.trim() || (agree ? $t(K + 'a_yes', 'Sorry. We put it right.') : ''), agree })); });
  const s = o ? steps(o) : [], a = o?.address, now = ask ? s.find(x => x.to === ask) : null; const collect = o?.service === 'collect'; const ready = !now ? true : now.asks === 'photo' ? pics.length > 0 : now.asks === 'code' ? (collect ? /^\d{4,6}$/.test(code) : /^\d{4,6}$/.test(code) || pics.length > 0) : now.asks === 'why' ? why.trim().length > 2 : true;
  const comes = !!o?.driver || o?.state === 'packed'; useEffect(() => { if (!comes) return; const t = setInterval(() => { if (AppState.currentState === 'active') l.load(); }, 15_000); return () => clearInterval(t); }, [comes, id, part]);
  return <View style={{ flex: 1 }}><Frame id={id} page="ShopStoreOrders" store={store} title={$t(K + 'order', 'Order')} sub={o ? [PW(o.state), o.laterAt ? $t(K + 'for_day', 'for {d}').replace('{d}', when(o.laterAt)) : when(o.at)].join(', ') : undefined}>
    <Wait v={o} err={l.err} load={l.load} />
    {o ? <><OrderNumber number={o.number} /><CameFromLine store={id} part={part} />{o.times ? <OrderTimes times={o.times} names={timeNames(collect)} style={{ marginBottom: S.md }} /> : null}
      {o.driver ? <StoreDriver d={o.driver} /> : null}
      {o.handCode ? <Card style={{ marginBottom: S.md }}><Text style={T.h3}>{$t(K + 'hand_code', 'Code for the delivery person')}</Text><Text style={[T.h1, { letterSpacing: 6, marginVertical: 4 }]} accessibilityLabel={o.handCode.split('').join(' ')}>{o.handCode}</Text><Text style={T.small}>{o.handStuck ? $t(K + 'hand_stuck', 'It was typed wrong too often. Make a new code and say it again.') : $t(K + 'hand_note', 'Say it when they take this packet. They type it on their phone.')}</Text><Btn small kind="ghost" style={{ marginTop: S.sm, alignSelf: 'flex-start' }} title={$t(K + 'hand_new', 'New code')} disabled={busy} onPress={() => run(async () => { const x = await keep.handCode(id, part); l.set({ ...o, ...x }); })} /></Card> : null}
      <Card>{o.lines.map(x => <View key={x.id} style={{ flexDirection: 'row', gap: S.md, alignItems: 'center', paddingVertical: S.sm }}><Pic uri={x.picture} size={48} /><View style={{ flex: 1 }}><Text style={[T.body, { fontWeight: '700' }]}>{x.name}</Text><Text style={T.small}>{[x.variant, (x.qty === 1 ? $t(K + 'piece', '1 piece') : $t(K + 'pieces', '{n} pieces').replace('{n}', String(x.qty)))].filter(Boolean).join(', ')}</Text><LineMissing sid={id} part={part} line={x.id} state={o.state} ifMissing={(o as any).ifMissing} missing={(o as any).missing} onDone={() => l.load()} /><LineWeigh sid={id} part={part} line={x.id} state={o.state} /></View><Text style={T.body}>{inr(x.price * x.qty)}</Text></View>)}
        <Row icon="wallet" title={inr(o.total)} sub={o.collectCash ? (o.cashBy === 'driver' ? $t(K + 'driver_cash', 'The driver takes {sum} in cash') : $t(K + 'take_cash', 'Take {sum} in cash')).replace('{sum}', inr(o.collectCash)) : o.payState === 'paid' ? $t(K + 'paid', 'Paid') : WAY(o.way)[0]} /></Card>
      <StorePackets sid={id} part={o} onDone={() => l.load()} />
      <Card style={{ marginTop: S.md }}><Row icon="user" title={a?.name || o.buyer?.name || $t(K + 'somebody', 'A buyer')} sub={SERVICE(o.service)[0]} onPress={o.buyer ? () => navigation.navigate('CreatorProfile', { id: o.buyer!.id }) : undefined} />
        {a ? <><Row icon="pin" title={a.text} sub={a.pin} onPress={() => Linking.openURL(addressLink(Platform.OS, a.lat != null ? `${a.lat},${a.lng}` : `${a.text} ${a.pin}`)).catch(() => {})} />{a.phone ? <Row icon="comment" title={a.phone} sub={o.callOnArrival ? $t(K + 'call_me', 'Wants a call when you arrive') : $t(K + 'phone', 'Phone')} onPress={() => Linking.openURL(`tel:${a.phone}`)} /> : null}<Text style={T.small}>{$t(K + 'addr_until', 'You see this only until the order is finished.')}</Text></> : null}</Card>
      {o.service === 'courier' && ['accepted', 'packed', 'picked_up', 'delivered'].includes(o.state) && hasPage(navigation, 'ShopSend') ? <Card style={{ marginTop: S.md }}><Row icon="send" title={$t(K + 'send_slip', 'Courier or post')} sub={o.state === 'picked_up' || o.state === 'delivered' ? $t(K + 'send_see', 'The slip and where it is') : $t(K + 'send_add', 'Add the slip when you have sent it')} onPress={() => goTo(navigation, 'ShopSend', { id: o.id })} /></Card> : null}
      {cancelAsk && o.cancelAsk?.state === 'asked' && o.state === 'accepted' ? <Card style={{ marginTop: S.md, borderWidth: 1, borderColor: C.violet }}><Text style={T.h3}>{$t(K + 'ca_title', 'The buyer asks to cancel')}</Text><Text style={T.small}>{[when(o.cancelAsk.at), o.cancelAsk.why].filter(Boolean).join(', ')}</Text>
        <Field label={$t(K + 'ca_why', 'Why not? (the buyer reads this)')} value={caWhy} onChangeText={setCaWhy} maxLength={300} />
        <View style={[wrap, { marginTop: S.sm }]}><Btn small kind="danger" title={$t(K + 'ca_yes', 'Yes, cancel it')} disabled={busy} onPress={() => run(async () => { l.set(await keep.answerCancel(id, part, { yes: true, why: '' })); show($t(K + 'ca_done_yes', 'Cancelled. The money goes back to the buyer.')); })} />
          <Btn small kind="ghost" title={$t(K + 'ca_no', 'No, we go on')} disabled={busy || caWhy.trim().length < 3} onPress={() => run(async () => { l.set(await keep.answerCancel(id, part, { yes: false, why: caWhy.trim() })); setCaWhy(''); show($t(K + 'ca_done_no', 'The buyer is told.')); })} /></View>
        <Text style={[T.small, { marginTop: S.sm }]}>{$t(K + 'ca_note', 'Answer before you pack it.')}</Text></Card> : null}
      {o.problems?.map(p => <Card key={p.id} style={{ marginTop: S.md }}><Text style={T.h3}>{$t(K + 'problem_' + p.what, p.what.charAt(0).toUpperCase() + p.what.slice(1))}</Text><Text style={T.body}>{p.text}</Text>{p.media.length ? <View style={[wrap, { marginTop: S.sm }]}>{p.media.map((m, i) => <Pic key={i} uri={m} size={84} label={$t(K + 'their_photo', "The buyer's photo")} />)}</View> : null}
        <Text style={[T.small, { marginTop: S.sm }]}>{p.want === 'new' ? $t(K + 'want_new', 'Wants a new one') : $t(K + 'want_money', 'Wants the money back')}</Text><ReturnStep id={id} part={part} p={p} busy={busy} run={run} done={() => l.load()} />
        {p.state === 'open' || p.state === 'staff' ? <><Field label={$t(K + 'your_answer', 'Your answer')} value={words[p.id] ?? ''} onChangeText={x => setWords(w => ({ ...w, [p.id]: x }))} maxLength={1000} multiline /><View style={[wrap, { marginTop: S.sm }]}><Btn small title={p.want === 'new' ? $t(K + 'send_new', 'Send a new one') : $t(K + 'give_back', 'Give the money back')} disabled={busy} onPress={() => answer(p.id, true)} />{p.state === 'open' ? <Btn small kind="ghost" title={$t(K + 'no_because', 'No, because…')} disabled={busy || (words[p.id]?.trim().length ?? 0) < 5} onPress={() => answer(p.id, false)} /> : null}</View>
          <Text style={[T.small, { marginTop: S.sm }]}>{p.state === 'staff' ? $t(K + 'staff_look', 'LoopVib is looking at it. You can still say yes.') : $t(K + 'no_note', 'If you say no, the buyer may ask LoopVib to look at it.')}</Text></> : <><Text style={T.small}>{p.answer}</Text>{p.state === 'agreed' && (p.back || p.want === 'new') ? <Text style={[T.body, { fontWeight: '700', marginTop: 4 }]}>{!p.back ? $t(K + 'do_new', 'Send the buyer a new one.') : (p.back.byHand ? $t(K + 'do_hand', 'It was paid in cash: give {p} back to the buyer.') : $t(K + 'do_back', '{p} goes back to the buyer the way it was paid.')).replace('{p}', inr(p.back.amount))}</Text> : null}</>}</Card>)}
      {ask && now ? <Card style={{ marginTop: S.md }}><Text style={T.h3}>{$t(K + 'do_' + now.to, now.label)}</Text>
        {now.asks === 'why' ? <><View style={[wrap, { marginTop: S.sm }]}>{(now.to === 'came_back' ? [$t(K + 'y_nobody', 'Nobody was at home'), $t(K + 'y_refused', 'The buyer did not take it')] : [$t(K + 'y_out', 'It is finished'), $t(K + 'y_closing', 'We are closing'), $t(K + 'y_busy', 'Too many orders'), $t(K + 'y_far', 'Too far for us')]).map(x => <Chip key={x} label={x} active={why === x} onPress={() => setWhy(x)} />)}</View><Field label={$t(K + 'why', 'Why?')} value={why} onChangeText={setWhy} maxLength={300} /><Text style={T.small}>{$t(K + 'why_seen', 'The buyer reads this. The whole amount goes back.')}</Text></> : null}
        {now.asks === 'photo' && now.to === 'packed' ? <Text style={[T.small, { marginTop: 4 }]}>{$t(K + 'photo_why', 'Take a photo of the packed order. It helps you if somebody says something was missing.')}</Text> : null}
        {now.asks === 'code' ? <><Field label={collect ? $t(K + 'code_collect', "The buyer's code") : $t(K + 'code_door', "The buyer's code, or take a photo")} value={code} onChangeText={x => setCode(x.replace(/\D/g, '').slice(0, 6))} keyboardType="number-pad" maxLength={6} /></> : null}
        {now.asks === 'photo' || (now.asks === 'code' && !collect) ? <View style={[wrap, { marginTop: S.md, alignItems: 'center' }]}>{pics.map(p => <Pressable key={p} accessibilityRole="button" accessibilityLabel={$t(K + 'photo_off', 'Take this photo away')} onPress={() => setPics(x => x.filter(y => y !== p))}><Pic uri={p} size={72} /></Pressable>)}<Btn small kind="ghost" icon="camera" title={$t(K + 'photo_take', 'Take a photo')} disabled={busy || pics.length > 3} onPress={() => take()} /></View> : null}
        <View style={[wrap, { marginTop: S.md }]}><Btn title={$t(K + 'do_' + now.to, now.label)} kind={now.kind === 'no' ? 'danger' : undefined} disabled={busy || !ready} onPress={() => go(now.to)} /><Btn kind="ghost" title={$t(K + 'back', 'Back')} onPress={() => setAsk(null)} /></View></Card>
        : <View style={{ marginTop: S.md, gap: S.sm }}>{s.map(x => <Btn key={x.to} title={$t(K + 'do_' + x.to, x.label)} kind={x.kind === 'main' ? undefined : 'ghost'} disabled={busy} onPress={() => press(x)} />)}</View>}
      {['packed', 'picked_up', 'delivered'].includes(o.state) && o.way === 'loopvib' ? <Section title={$t(K + 'bill', 'Bill')}><PaperFiles path={billOf({ order: o.orderId, part: o.id, store: id })} name={o.number} show={show} /></Section> : null}
      {o.photos?.length ? <Section title={$t(K + 'photos', 'Photos of this order')}><View style={wrap}>{o.photos.map((p, i) => <Image key={i} source={{ uri: showUrl(p.url) ?? p.url }} style={{ width: 104, height: 104, borderRadius: R.md }} accessibilityLabel={$t(K + 'photo_of', 'Photo: {w}').replace('{w}', PW(p.step as PartState) ?? p.step)} />)}</View></Section> : null}
      {o.steps?.length ? <Section title={$t(K + 'steps', 'Steps')}><Card>{o.steps.map((x, i) => <Row key={i} icon="check" title={PW(x.state)} sub={[when(x.at), x.why].filter(Boolean).join(', ')} />)}</Card></Section> : null}</> : null}
  </Frame>{toast}</View>;
}
