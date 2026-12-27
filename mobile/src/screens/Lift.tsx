import { cancelWords } from '../shop/cancelRule';
import { sayWith } from '../lib/sayWith';
import { LiftMeMore, LiftOrderMore } from '../shop/MoreParts';
import { withParams } from '../components/RouteGuard';
// Lifts, the person's pages (features.lift and one switch for each kind, all OFF; server lift.py, lift_stars.py, lift_tips by vibeloop5). The fare goes straight to the driver; LoopVib takes only its own fee.
import { TourSpot } from '../components/Tour';
import { vsp } from '../theme/tokens';
import { noGreen } from '../theme/skylineTheme';
// Every answer comes from the server: what is off in this place, or by this person, is not drawn. Orders already made stay open when the part is switched off.
import React, { useCallback, useEffect, useRef, useState } from 'react';
import { dropDraft, loadDraft, useDraft } from '../lib/draft';
import { AppState, Linking, Pressable, Text, View } from 'react-native';
import { C, S, T } from '../theme/tokens';
import { Avatar, Btn, Card, Chip, Field, Header, LoadState, Row, Screen, Segmented, Tag, ToggleRow, useToast } from '../components/UI';
import { OrderNumber, OrderTimes } from '../components/OrderTimes';
import { PaySheet } from '../components/PaySheet';
import { SkyStars } from '../components/SkyGlyph';
import { Map } from '../chat/LiveLocation';
import { FromTo } from '../lift/where';
import { TrackLinks } from '../shop/TrackLinks';
import { LiftProof } from '../lift/LiftProof';
import { WaitCard } from '../lift/WaitCard';
import { FreeHours, NewTime } from '../lift/Planned';
import { FareParts, addsLine, waitsLine } from '../lift/FareParts';
import { FareWave, NightRide, WayTogether } from '../components/engines/live27/roadRide';
import { BusyLine, RidesCard } from '../lift/RidesCard';
import { DriverBar, EtaPill } from '../lift/compact';
import { SaidPick } from '../shop/DriverStars';
import type { Said } from '../shop/driverStarsRules';
import { CodeTiles, Dock, SkyTop, TripBar } from '../lift/look';
import { call } from '../lib/api';
import { useFiles } from '../components/useFiles';
import { ShopBanners } from '../shop/Banners';
import { RateRing } from '../components/RateRing';
import { t as $t, useFeature, useSwitch } from '../lib/config';
import { confirm } from '../lib/dialog';
import { clockTime, date, inr } from '../lib/locale';
import { paise } from '../lib/ownPeople';
import { isOver as tapOver, stateWord as tapState, type OneTapOrder } from '../lib/onetapRules';
import { HALF, days, firstTime, freeWord, isOver, newKey, onDay, sameDay, seatsWord, serviceName, sorted, starsLine, stateWord, stepOf, timeNames, together, vehicleLine, wayLine, type Driver, type Found, type Going, type Home, type Kind, type Order, type Pay, type Place, type Service, type Sort } from '../lib/lift';
import { CODE, ownApi, type OwnApp } from './OwnApp';
import { bold, failed, gap, head, useLoad, wrap } from './shop/bits';
import { useCash, usePayShown } from '../lib/payShown';
import { HandyRow } from '../handy/Row';

const e = encodeURIComponent; const when = (at: number) => (sameDay(at, Date.now()) ? clockTime(at) : `${date(at, { weekday: 'short', day: 'numeric', month: 'short' })}, ${clockTime(at)}`);
const api = {
  home: (p?: Place | null) => call<Home>('GET', p ? `/lift?lat=${p.lat}&lng=${p.lng}` : '/lift'), mine: (off: string[]) => call<Home>('PUT', '/lift/me', { off }),
  search: (b: object) => call<Found>('POST', '/lift/search', b), ask: (b: object) => call<Order>('POST', '/lift/orders', { ...b, cancelOk: true /* the price card shows the rule for cancelling */ }), one: (id: string) => call<Order>('GET', `/lift/orders/${e(id)}`),
  list: (over: boolean, cursor = '') => call<{ items: Order[]; next: string | null }>('GET', `/lift/orders?side=person&over=${over}${cursor ? `&cursor=${e(cursor)}` : ''}`),
  pick: (id: string, answerId?: string, code?: string) => call<Order & { pay: Pay }>('POST', `/lift/orders/${e(id)}/pick`, { ...(answerId ? { answerId } : {}), ...(code?.trim() ? { code: code.trim() } : {}) }), cancel: (id: string, why: string) => call<Order>('POST', `/lift/orders/${e(id)}/cancel`, { why }), notThere: (id: string) => call<Order>('POST', `/lift/orders/${e(id)}/not-there`, {}),
};
const off = () => <LoadState empty={$t('app.lift.off', 'Lifts aren’t open here yet.')} />;
const driverSub = (d: Driver) => [vehicleLine(d.vehicle), starsLine(d, $t)].filter(Boolean).join(', ');
const Line = ({ a, b, strong }: { a: string; b: string; strong?: boolean }) => <View style={{ flexDirection: 'row', justifyContent: 'space-between', gap: S.md, paddingVertical: vsp(5) }}><Text style={[T.body, { flex: 1 }, strong && { fontWeight: '800' }]}>{a}</Text><Text style={[bold(), strong && { fontWeight: '800' }]}>{b}</Text></View>;
/** What is paid, to whom, before anybody presses yes. */
const toDriver = (cash: boolean) => cash ? $t('app.lift.to_driver', 'To the driver, cash or UPI') : $t('app.lift.to_driver_upi', 'To the driver, by UPI');
const Money = ({ price, fee }: { price: number; fee: number | null | undefined }) => { const cash = useCash('driver'); const all = together(price, fee); return <><Line a={toDriver(cash)} b={inr(price)} />{!fee ? null : <Line a={$t('app.lift.our_fee', 'LoopVib’s fee, now')} b={inr(fee)} />}{all === null || !fee ? null : <Line strong a={$t('app.lift.all', 'All together')} b={inr(all)} />}</>; };
const FromToText = ({ o }: { o: Order }) => <>{([[noGreen('#0B8A5A'), o.from], ['#C2253C', o.to]] as const).map(([c, p], i) => <View key={i} style={{ flexDirection: 'row', gap: S.md, alignItems: 'flex-start', paddingVertical: vsp(5) }}><View style={{ width: 12, height: 12, borderRadius: 6, marginTop: 5, backgroundColor: c }} /><View style={{ flex: 1 }}><Text style={bold()}>{p.name}</Text>{p.text ? <Text style={T.small}>{p.text}</Text> : null}</View></View>)}</>;
function useBusy() { const { toast, show } = useToast(); const [busy, setBusy] = useState(false); const run = async (fn: () => Promise<unknown>) => { if (busy) return; setBusy(true); try { await fn(); } catch (x) { show(failed(x), 'err'); } finally { setBusy(false); } }; return { toast, show, busy, run }; }
const Page = ({ title, sub, right, toast, foot, onRefresh, children }: { title: string; sub?: string; right?: React.ReactNode; /** the bar over the bottom edge: it stays while the page moves */ foot?: React.ReactNode; toast?: React.ReactNode; onRefresh?: () => void; children: React.ReactNode }) => <View style={{ flex: 1 }}><Screen onRefresh={onRefresh}><SkyTop lift title={title} sub={sub} right={right} />{children}{foot ? <View style={{ height: 96 }} /> : null}</Screen>{foot}{toast}</View>;
const orderTitle = (o: Order) => `${serviceName(o.service, $t)}, ${o.to.name}`;

/** One door: what runs now on top, then every way to go, eat, send or shop that is on for this person. */
export function LiftGo({ navigation }: any) {
  const on = useSwitch('lift'), own = useSwitch('ownApps'), shop = useSwitch('shop'), tap = useSwitch('oneTapOrders'), raji = useSwitch('liftRaji');
  const { d, load, state } = useLoad(async () => { const none = <A,>(p: Promise<A>) => p.catch(() => null); const [home, apps, orders] = await Promise.all([on ? api.home() : null, own ? none(ownApi.list()) : null, tap ? none(call<{ items: OneTapOrder[] }>('GET', '/onetap/orders')) : null]); return { home, apps: (apps?.items ?? []).filter((a: OwnApp) => a.on), orders: (orders?.items ?? []).filter(o => !tapOver(o.state)).slice(0, 5) }; }, [on, own, tap]);
  const go = (r: string, p?: object) => () => navigation.navigate(r, p); const run = d ? [...(d.home?.running ?? [])] : [];
  const title = $t('app.lift.go', 'Go'); if (!on) return <Page title={title}>{off()}<HandyRow sec="move" ids={['fair-cost-of-a-shared-lift', 'meet-half-way', 'will-it-fit', 'rain-clock']} navigation={navigation} /></Page>;
  return <Page title={title} sub={$t('app.lift.go_sub', 'Everything that brings you or your things somewhere')} foot={<Dock on="ride" navigation={navigation} />} onRefresh={load}>{state}<TargetCard /><LiftMeMore />{d ? <>{run.length || d.orders.length ? null : <ShopBanners page="lift" />}
    {run.length || d.orders.length ? <Card style={{ marginBottom: S.md, paddingVertical: vsp(4) }}>{run.map(o => <Row key={o.id} icon={o.service === 'parcel' ? 'gift' : 'pin'} title={orderTitle(o)} sub={[stateWord(o, $t), o.laterAt ? when(o.laterAt) : ''].filter(Boolean).join(', ')} onPress={go('LiftOrder', { id: o.id })} />)}{d.orders.map(o => <Row key={o.id} icon="bolt" title={d.apps.find(a => (CODE[a.id] ?? a.id) === o.app)?.name ?? o.text ?? $t('app.lift.order', 'Order')} sub={tapState(o.state)} onPress={go('OneTap')} />)}</Card> : null}
    <Card style={{ paddingVertical: vsp(4) }}>{d.home?.services.some(s => s.key !== 'parcel') || d.home?.services.length === 0 ? <Row icon="users" title={$t('app.lift.lifts', 'Lifts')} sub={$t('app.lift.lifts_sub', 'With somebody going your way')} onPress={go('LiftFind')} /> : null}
      {d.home?.services.some(s => s.key === 'parcel') ? <Row icon="gift" title={$t('app.lift.parcel.title', 'Send a parcel')} sub={$t('app.lift.parcel.sub', 'Somebody on the way brings it')} onPress={go('LiftParcel')} /> : null}
      {d.apps.map(a => <Row key={a.id} icon="bolt" title={a.name} sub={a.line || undefined} onPress={go('OwnApp', { id: a.id })} />)}{shop ? <Row icon="shop" title={$t('app.shop.vibe', 'VIBE STORE')} sub={$t('app.lift.shop_sub', 'Stores near you')} onPress={go('ShopHome')} /> : null}{raji && d.home?.parts.includes('liftRaji') ? <Row icon="chat" title={$t('app.lift.raji', 'Ask RAJI')} sub={$t('app.lift.raji_sub', 'Say where and when. You choose and book yourself.')} onPress={go('ShopHelp', { from: 'lift' })} /> : null}</Card>
    <Card style={{ ...gap, paddingVertical: vsp(4) }}><TourSpot id="parcel.track"><Row icon="archive" title={$t('app.lift.mine', 'My lifts and parcels')} onPress={go('LiftMine')} /></TourSpot><Row icon="gear" title={$t('app.lift.choice', 'My choice')} sub={$t('app.lift.choice_sub', 'Show only what you use')} onPress={go('LiftChoice')} /><Row icon="motion" title={$t('app.lift.drive', 'Drive with LoopVib')} sub={$t('app.lift.drive_sub', 'Take people and parcels on your way')} onPress={go('LiftWork')} /></Card></> : null}</Page>;
}

const SORTS = (): [Sort, string][] => [['soon', $t('app.lift.soonest', 'Soonest')], ['cheap', $t('app.lift.cheapest', 'Cheapest')], ['stars', $t('app.lift.best_stars', 'Most stars')]];
/** When: now, or a day and a time. */
export function When({ at, set }: { at: number; set: (at: number) => void }) {
  const now = Date.now();
  return <Card style={gap}><Text style={bold()}>{$t('app.lift.when', 'When?')}</Text><View style={[wrap, gap]}>{days(now).map(d => <Chip key={d} label={sameDay(d, now) ? $t('app.lift.today', 'Today') : date(d, { weekday: 'short', day: 'numeric' })} active={sameDay(d, at)} onPress={() => set(onDay(at, d, now))} />)}</View>
    <View style={[wrap, gap, { alignItems: 'center' }]}><Btn small kind="ghost" title={$t('app.lift.earlier', 'Earlier')} disabled={at - HALF < firstTime(now)} onPress={() => set(at - HALF)} /><Text style={[T.h2, { minWidth: 96, textAlign: 'center' }]} accessibilityLiveRegion="polite">{clockTime(at)}</Text><Btn small kind="ghost" title={$t('app.lift.later', 'Later')} onPress={() => set(at + HALF)} /></View></Card>;
}
/** Where, when, how many: then only people on the same way, and what each kind of lift costs here. Nothing is booked on this page without a clear yes. */
export function LiftFind({ route, navigation }: any) {
  const on = useSwitch('lift'); const { toast, show, busy, run } = useBusy(); const [from, setFrom] = useState<Place | null>(route?.params?.from ?? null); const [to, setTo] = useState<Place | null>(route?.params?.to ?? null);
  const said = route?.params ?? {}, saidAt = Number(said.at) > Date.now() ? Number(said.at) : 0;      // what RAJI wrote down: the person sees it and can change it
  const [plan, setPlan] = useState<'now' | 'later'>(saidAt ? 'later' : 'now'); const [at, setAt] = useState(() => saidAt || firstTime(Date.now()));
  const [seats, setSeats] = useState(() => Math.min(6, Math.max(1, Math.floor(Number(said.seats)) || 1))); const [women, setWomen] = useState(false); const [by, setBy] = useState<Sort>('soon'); const [found, setFound] = useState<Found | null>(null); const [yes, setYes] = useState<{ k?: Kind; g?: Going } | null>(null);
  useEffect(() => { if (from || to || saidAt) return; loadDraft<{ from: Place | null; to: Place | null; seats: number }>('liftFind').then(d => { if (!d) return; setFrom(d.from); setTo(d.to); setSeats(d.seats); }); }, []);      // the last search typed here comes back after a restart
  useDraft('liftFind', from || to ? { from, to, seats } : null);
  const { d: home, state } = useLoad(() => (on ? api.home(from) : Promise.resolve(null)), [on, from?.lat, from?.lng]); const has = (p: string) => !!home?.parts.includes(p); const planned = has('liftPlanned') && plan === 'later';
  const fresh = () => { setFound(null); setYes(null); }; const say = (m: string) => show(m, 'err');
  const body = () => ({ from, to, seats, women: has('liftWomen') && women, laterAt: planned ? at : null });
  const look = () => run(async () => { const r = await api.search(body()); setYes(null); setFound({ ...r, people: r.people.filter(p => p.service !== 'parcel'), services: r.services.filter(s => s.service !== 'parcel') }); });
  const looked = useRef(false); const ask = !!home && !!(said.tripId || said.service) && !!from && !!to;
  useEffect(() => { if (ask && !looked.current) { looked.current = true; look(); } }, [ask]);      // one look, nothing is booked
  const first = <A,>(l: A[], is: (x: A) => boolean) => [...l.filter(is), ...l.filter(x => !is(x))];
  const title = $t('app.lift.lifts', 'Lifts'); if (!on) return <Page title={title}>{off()}</Page>;
  if (yes && from && to) return <Book {...yes} body={body()} offer={!!found?.offer} at={planned ? at : null} onBack={() => setYes(null)} onDone={o => { setYes(null); setFound(null); void dropDraft('liftFind'); navigation.replace('LiftOrder', { id: o.id }); }} />;
  return <Page title={title} sub={$t('app.lift.who', 'Who goes your way?')} toast={toast}>
    <FromTo from={from} to={to} say={say} door set={b => { if ('from' in b) setFrom(b.from ?? null); if ('to' in b) setTo(b.to ?? null); fresh(); }} /><BusyLine at={from} more={next => <FareWave next={next} />} />
    {home && from && !home.services.some(s => s.key !== 'parcel') ? <Card style={gap}><Text style={T.body}>{$t('app.lift.not_here', 'No lifts in this place yet.')}</Text></Card> : <>
      {has('liftPlanned') ? <Segmented style={gap} options={[{ key: 'now', label: $t('app.lift.now', 'Now') }, { key: 'later', label: $t('app.lift.plan', 'Plan a time') }]} value={plan} onChange={k => { setPlan(k); fresh(); }} /> : null}
      {planned ? <><When at={at} set={x => { setAt(x); fresh(); }} /><FreeHours at={at} from={from} service={home?.services.find(s => ['car', 'auto', 'bike'].includes(s.key))?.key ?? 'car'} /></> : null}
      <Card style={gap}><Text style={bold()}>{$t('app.lift.seats', 'Seats')}</Text><View style={[wrap, gap]}>{[1, 2, 3, 4, ...(seats > 4 ? [seats] : [])].map(n => <Chip key={n} label={String(n)} active={seats === n} onPress={() => { setSeats(n); fresh(); }} />)}</View>{has('liftWomen') ? <ToggleRow label={$t('app.lift.women', 'Only women who drive')} value={women} onChange={v => { setWomen(v); fresh(); }} /> : null}</Card>
      <TourSpot id="lift.find"><Btn style={gap} title={$t('app.lift.show', 'Show who goes my way')} icon="search" disabled={busy || !from || !to} onPress={look} /></TourSpot></>}
    {!home && state ? <View style={gap}>{state}</View> : null}
    {found ? <>
      {found.people.length ? <><Text style={head()}>{found.people.length === 1 ? $t('app.lift.one_goes', '1 goes your way') : $t('app.lift.n_go', '{n} go your way').replace('{n}', String(found.people.length))}</Text>{found.people.length > 1 ? <View style={[wrap, { marginBottom: S.sm }]}>{SORTS().map(([k, l]) => <Chip key={k} label={l} active={by === k} onPress={() => setBy(k)} />)}</View> : null}
        {from && to ? <WayTogether found={found} from={from} to={to} onSee={g => setYes({ g })} /> : null}
        {first(sorted(found.people, by), p => p.tripId === said.tripId).map(p => <Card key={p.tripId} style={{ marginBottom: S.sm }}><View style={{ flexDirection: 'row', gap: S.md, alignItems: 'center' }}><Avatar name={p.name} uri={p.avatar} size={44} /><View style={{ flex: 1, minWidth: 0 }}><Text style={bold()}>{p.name}</Text><Text style={T.small}>{driverSub(p)}</Text></View><Text style={bold()}>{inr(p.price)}</Text></View>
          <Text style={[T.body, { marginTop: S.sm }]}>{when(p.leaveAt)}, {sayWith($t('app.lift.to_word', '{y} to {x}'), p.to, p.from)}</Text><Text style={T.small}>{[`${p.km} km`, freeWord(p.free, $t), p.womenOnly ? $t('app.lift.women_only', 'Women only') : ''].filter(Boolean).join(', ')}</Text><Btn small style={{ marginTop: S.sm, alignSelf: 'flex-start' }} title={$t('app.lift.see', 'See')} onPress={() => setYes({ g: p })} /></Card>)}</> : null}
      {found.services.length ? <><Text style={head()}>{$t('app.lift.just_me', 'Only for me')}</Text><Card style={{ paddingVertical: vsp(4) }}>{first(found.services, k => k.service === said.service).map(k => <Row key={k.service + (k.kind ?? '')} icon="pin" title={k.kindName ?? serviceName(k.service, $t)} sub={[k.least === k.most ? inr(k.least) : sayWith($t('app.lift.to_word', '{y} to {x}'), inr(k.most), inr(k.least)), wayLine(k.km, k.minutes, k.about, $t), k.freeNow === 0 ? $t('app.lift.none_free', 'nobody free now') : ''].filter(Boolean).join(', ')} onPress={() => setYes({ k })} />)}</Card></> : null}
      {found.closed?.filter(c => c.service !== 'parcel').length ? <Card style={gap}>{found.closed.filter(c => c.service !== 'parcel').map(c => <Text key={c.service} style={T.small}>{c.why}</Text>)}</Card> : null}
      {!found.people.length && !found.services.length ? <View style={gap}><LoadState empty={$t('app.lift.none', 'Nobody goes your way right now. Try another time.')} /></View> : null}</> : null}</Page>;
}
/** The price and the fee apart, before the yes. For a lift only for me the drivers near answer, and the person chooses. */
export function Book({ k, g, body, offer, at, onBack, onDone }: { k?: Kind; g?: Going; body: object; offer: boolean; at: number | null; onBack: () => void; onDone: (o: Order) => void }) {
  const { toast, show, busy, run } = useBusy(); const key = useRef(newKey()); const [own, setOwn] = useState(''); const [tell, setTell] = useState(false); const amount = tell ? paise(own) : null; const cash = useCash('driver'); const s = (k?.service ?? g?.service) as Service; const fee = (k ?? g)?.fee?.amount;
  const send = () => run(async () => { try { onDone(await api.ask({ ...body, key: key.current, service: s, ...(k?.kind ? { kind: k.kind } : {}), ...(g ? { tripId: g.tripId, laterAt: g.leaveAt > Date.now() + 10 * 60_000 ? (body as { laterAt: number | null }).laterAt : null } : {}), ...(amount !== null ? { offer: amount } : {}) })); } catch (x: any) { const d = x?.body?.detail; if (d?.code === 'offer') { show($t('app.lift.offer_between', 'Offer between {a} and {b}').replace('{a}', inr(d.least)).replace('{b}', inr(d.most)), 'err'); return; } throw x; } });
  return <View style={{ flex: 1 }}><Screen><Header title={g ? g.name : k?.kindName ?? serviceName(s, $t)} sub={g ? when(g.leaveAt) : at ? when(at) : $t('app.lift.now', 'Now')} onBack={onBack} />
    {g ? <Card><View style={{ flexDirection: 'row', gap: S.md, alignItems: 'center' }}><Avatar name={g.name} uri={g.avatar} size={52} /><View style={{ flex: 1 }}><Text style={bold()}>{g.name}</Text><Text style={T.small}>{starsLine(g, $t)}</Text></View></View><Text style={[T.body, gap]}>{vehicleLine(g.vehicle)}</Text><Text style={T.small}>{$t('app.lift.plate_later', 'Papers checked. You see the number plate after you book.')}</Text></Card>
      : <Card><Text style={T.body}>{$t('app.lift.how', 'Drivers near you are asked. You see who says yes and the price of each, and you choose.')}</Text>{k ? <Text style={[T.small, gap]}>{wayLine(k.km, k.minutes, k.about, $t)}</Text> : null}</Card>}
    <Card style={gap}><Text style={bold()}>{$t('app.lift.you_pay', 'What you pay')}</Text>{g ? <Money price={g.price} fee={fee} /> : k ? <><Line a={toDriver(cash)} b={k.least === k.most ? inr(k.least) : sayWith($t('app.lift.to_word', '{y} to {x}'), inr(k.most), inr(k.least))} />{!fee ? null : <Line a={$t('app.lift.our_fee', 'LoopVib’s fee, now')} b={inr(fee)} />}{k.adds?.length ? <Text style={[T.small, { marginTop: 4 }]}>{addsLine(k.adds)}</Text> : null}{k.waits ? <Text style={[T.small, { marginTop: 4 }]}>{waitsLine(k.waits)}</Text> : null}</> : null}{fee ? <Text style={[T.small, { marginTop: 4 }]}>{$t('app.lift.pay_note', 'The fee is paid only when a driver said yes and you choose them. If the driver cancels, it comes back.')}{(k ?? g)?.cancel ? ` ${cancelWords((k ?? g)!.cancel!, $t, true)}` : ''}</Text> : null}</Card>
    {offer ? <Card style={gap}><ToggleRow label={$t('app.lift.offer', 'Offer another price')} value={tell} onChange={setTell} />{tell ? <Field label={$t('app.lift.offer_amount', 'Your price in rupees')} value={own} onChangeText={setOwn} keyboardType="decimal-pad" maxLength={9} /> : null}</Card> : null}
    <Btn style={gap} title={g ? $t('app.lift.ask_one', 'Ask {a}').replace('{a}', g.name) : $t('app.lift.ask_all', 'Ask the drivers')} disabled={busy || (tell && amount === null)} onPress={send} /><Text style={[T.small, gap, { textAlign: 'center' }]}>{$t('app.lift.no_money_yet', 'Asking costs nothing.')}</Text></Screen>{toast}</View>;
}

const Bar = ({ o }: { o: Order }) => { const n = stepOf(o.state); if (n === null) return null; const w = [$t('app.lift.b_booked', 'Booked'), $t('app.lift.b_here', 'Here'), $t('app.lift.b_way', 'On the way'), o.service === 'parcel' ? $t('app.lift.b_given', 'Given') : $t('app.lift.b_done', 'Arrived')];
  return <View><View style={{ marginTop: S.md }}><TripBar part={n / w.length} /></View><View accessible accessibilityLabel={w[n - 1]} style={{ flexDirection: 'row', gap: 6, marginTop: S.md }}>{w.map((x, i) => <View key={x} style={{ flex: 1 }}><View style={{ height: 5, borderRadius: 3, backgroundColor: i < n ? C.violet : C.line }} /><Text style={[T.small, { marginTop: 5, fontWeight: i === n - 1 ? '800' : '500' }]}>{x}</Text></View>)}</View></View>; };
const Code = ({ code, note }: { code: string; note: string }) => <Card style={gap}><Text style={T.small}>{note}</Text><View accessibilityLabel={code.split('').join(' ')}><CodeTiles code={code} /></View></Card>;
/** One order from asking to the stars. It is asked again by itself while the page is open; an old answer never replaces a newer one. */
function LiftOrderBody({ route, navigation }: any) {
  const shareRide = useSwitch('trackLinks'); const [sharing, setSharing] = useState(false);
  const compact = useFeature('lookCompact'), offers = useSwitch('shopOffers'), feeOn = usePayShown('lift_fee'); const [code, setCode] = useState('');
  const id = String(route?.params?.id ?? ''); const cash = useCash('driver'); const { toast, show, busy, run } = useBusy(), files = useFiles(show); const [d, setD] = useState<Order | null>(null); const [err, setErr] = useState<string | null>(null); const [pay, setPay] = useState<Pay>(null); const [tall, setTall] = useState(false); const n = useRef(0); const tips = useSwitch('liftTips'), safe = useSwitch('safeArrival'), raji = useSwitch('liftRaji'); const { d: home } = useLoad(() => (raji ? api.home() : Promise.resolve(null)), [raji]);
  const put = (o: Order) => { n.current++; setD(o); setErr(null); };
  const load = useCallback(async () => { if (AppState.currentState !== 'active' || !id) return; const me = ++n.current; try { const o = await api.one(id); if (me === n.current) { setD(o); setErr(null); if (o.state !== 'paying') setPay(null); } } catch (x) { if (me === n.current) setErr(failed(x)); } }, [id]);
  const mine = d?.side !== 'driver'; useEffect(() => { if (!mine) navigation.replace('LiftJob', { id }); }, [mine]);   // eslint-disable-line react-hooks/exhaustive-deps -- this page is the passenger's: a driver who comes here by an old link gets their own page
  const over = !!d && isOver(d.state), fast = d?.state === 'asking' || d?.state === 'paying';
  useEffect(() => { setD(null); load(); }, [load]); useEffect(() => { if (over) return; const t = setInterval(load, fast ? 5000 : 15_000); const a = AppState.addEventListener('change', s => { if (s === 'active') load(); }); return () => { clearInterval(t); a.remove(); }; }, [load, over, fast]);
  if (!d || !mine) return <Page title={$t('app.lift.order', 'Order')}><LoadState loading={!err} err={err} onRetry={load} /></Page>;
  const pick = (answerId?: string) => run(async () => { const r = await api.pick(d.id, answerId, answerId ? code : undefined); put(r); if (r.state === 'paying' && r.pay?.payUrl) setPay(r.pay); });
  const back = d.feeBackAmount && d.fee && d.feeBackAmount < d.fee ? $t('app.lift.back_part', '{a} of your {b} fee comes back.').replace('{a}', inr(d.feeBackAmount)).replace('{b}', inr(d.fee)) : d.feeBack === true ? $t('app.lift.back_yes', 'Your fee comes back.') : d.feeBack === false ? $t('app.lift.back_no', 'It is late now: the fee doesn’t come back.') : ''; const paidFee = ['booked', 'here'].includes(d.state) && !!d.fee;
  const stop = () => run(async () => { if (await confirm({ title: $t('app.lift.cancel_q', 'Cancel this?'), message: [paidFee ? back : '', d.driver && d.state !== 'asking' ? $t('app.lift.cancel_tell', '{a} is told at once.').replace('{a}', d.driver.name) : ''].filter(Boolean).join(' ') || undefined, ok: $t('app.lift.cancel_yes', 'Yes, cancel') })) put(await api.cancel(d.id, '')); });
  const missing = () => run(async () => { if (await confirm({ title: $t('app.lift.missing_q', 'Did the driver not come?'), message: $t('app.lift.missing_m', 'The order ends. Your fee comes back and our team looks at it.'), ok: $t('app.lift.missing_yes', 'The driver didn’t come') })) put(await api.notThere(d.id)); });
  const t = d.live?.at, v = d.driver?.vehicle;
  return <Page title={stateWord(d, $t)} sub={serviceName(d.service, $t)} toast={<>{toast}<PaySheet order={pay} title={$t('app.lift.fee_title', 'LoopVib’s fee')} amount={pay?.amount ?? d.fee ?? undefined} onClose={() => { setPay(null); load(); }} /></>} onRefresh={load}>
    {err ? <Text style={[T.small, { marginBottom: S.sm }]}>{$t('app.lift.old', 'No connection. This may be a little old.')}</Text> : null}
    <Card><FromToText o={d} /><Text style={T.small}>{[d.laterAt ? when(d.laterAt) : '', `${d.km} km`, d.service === 'parcel' ? '' : seatsWord(d.seats, $t)].filter(Boolean).join(', ')}</Text><Bar o={d} /><OrderNumber number={d.number} /></Card><OrderTimes times={d.times} names={timeNames(d, $t)} style={gap} />
    {d.live && d.map ? <View style={gap}>{compact ? <EtaPill o={d} /> : null}<Map at={d.live} you={d.state === 'riding' ? d.to : d.from} youName={d.state === 'riding' ? $t('app.lift.end', 'End') : $t('app.lift.start', 'Start')} bg={d.map} letter={(d.driver?.name ?? '?').charAt(0).toUpperCase()} tall={tall} /><Btn small kind="ghost" style={{ alignSelf: 'flex-start', marginTop: 6 }} title={tall ? $t('app.lift.smaller', 'Smaller map') : $t('app.lift.bigger', 'Bigger map')} onPress={() => setTall(!tall)} />{t ? <Text style={T.small}>{$t('app.lift.seen', 'Seen at {t}. Gone when it ends.').replace('{t}', clockTime(t))}</Text> : null}</View> : null}
    <NightRide o={d} />
    {d.state === 'asking' ? <Card style={gap}><Text style={bold()} accessibilityLiveRegion="polite">{d.answers?.length ? $t('app.lift.choose_one', 'They can take you. Choose one') : $t('app.lift.waiting', 'Waiting for an answer')}</Text>{d.until ? <Text style={T.small}>{$t('app.lift.until', 'Open until {t}').replace('{t}', when(d.until))}</Text> : null}
      {d.answers?.map(a => <View key={a.id} style={{ flexDirection: 'row', alignItems: 'center', gap: S.md, marginTop: S.md }}><Avatar name={a.name} uri={a.avatar} size={42} /><View style={{ flex: 1, minWidth: 0 }}><Text style={bold()}>{a.name}, {inr(a.price)}</Text><Text style={T.small}>{driverSub(a)}</Text></View><Btn small title={$t('app.lift.choose', 'Choose')} disabled={busy} onPress={() => pick(a.id)} /></View>)}{offers && feeOn && d.answers?.length ? <Field label={$t('app.lift.code_fee', 'Code for LoopVib’s fee (optional)')} value={code} onChangeText={x => setCode(x.toUpperCase().replace(/[^A-Z0-9]/g, '').slice(0, 24))} autoCapitalize="characters" /> : null}</Card> : null}
    {d.state === 'paying' ? <Card style={gap}>{d.price !== null ? <Money price={d.price} fee={d.fee} /> : null}{d.cancel ? <Text style={[T.small, { marginTop: 4 }]}>{cancelWords(d.cancel, $t, true)}</Text> : null}{d.until ? <Text style={T.small}>{$t('app.lift.held', 'The seat is kept for you until {t}.').replace('{t}', clockTime(d.until))}</Text> : null}<Btn style={gap} title={$t('app.lift.pay', 'Pay {a}').replace('{a}', inr(d.fee))} disabled={busy} onPress={() => pick()} /></Card> : null}
    {compact && d.driver && !['asking', 'paying'].includes(d.state) ? <DriverBar o={d} onChat={d.chat && d.chatOpen !== false ? () => navigation.navigate('ChatRoom', { convId: d.chat }) : undefined} share={shareRide && !over ? <Btn small icon="send" title={$t('app.lift.share_live', 'Share live location')} onPress={() => setSharing(!sharing)} /> : null} /> : null}{!compact && d.driver && !['asking', 'paying'].includes(d.state) ? <Card style={gap}><View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: S.md, alignItems: 'center' }}><Avatar name={d.driver.name} uri={d.driver.avatar} size={48} /><View style={{ flex: 1, minWidth: 0 }}><Text style={T.h3}>{v?.plate || d.driver.name}</Text><Text style={T.small}>{[v?.plate ? d.driver.name : '', driverSub(d.driver)].filter(Boolean).join(', ')}</Text></View>{d.chat && d.chatOpen !== false ? <Btn small iconOnly icon="chat" title={$t('app.lift.chat', 'Chat')} onPress={() => navigation.navigate('ChatRoom', { convId: d.chat })} /> : null}</View>{d.chat && d.chatOpen === false ? <Text style={[T.small, gap]}>{$t('app.lift.chat_closed', 'This chat is closed')}</Text> : null}{d.price !== null ? <View style={gap}><Line a={toDriver(cash)} b={inr(d.price)} /></View> : null}</Card> : null}
    {d.code ? <Code code={d.code} note={d.service === 'parcel' ? $t('app.lift.code_parcel', 'Say this code when the driver takes the parcel.') : $t('app.lift.code', 'Say this code when you get in. First look at the number plate.')} /> : null}{d.endCode ? <Code code={d.endCode} note={d.service === 'parcel' ? $t('app.lift.code_end', 'For the one who receives it. They say it at the door, with the parcel in their hand.') : $t('app.lift.code_arrive', 'Say this code when you have arrived.')} /> : null}
    <LiftProof order={d} />
    {d.service !== 'parcel' && !over ? <SplitCard o={d} put={put} run={run} /> : null}<WaitCard w={(d as any).wait} /><FareParts parts={d.fareParts} waits={d.waits} before={!over && d.state !== 'riding'} />{over ? null : <NewTime o={d as any} put={put} run={run} busy={busy} When={When} />}{d.service !== 'parcel' ? <RidesCard o={d} put={put} run={run} /> : null}
    {shareRide && !over && !compact ? <Chip icon="send" label={$t('app.lift.share_ride', 'Share ride')} active={sharing} onPress={() => setSharing(!sharing)} /> : null}{sharing && !over ? <TrackLinks ride ref_={d.id} show={show} /> : null}
    {!over && !['asking', 'paying'].includes(d.state) && safe ? <Card style={{ ...gap, paddingVertical: vsp(4) }}><TourSpot id="lift.safe"><Row icon="shield" title={$t('app.lift.safe', 'Share my way')} sub={$t('app.lift.safe_sub', 'People you trust see when you arrive')} onPress={() => navigation.navigate('SafeArrival')} /></TourSpot></Card> : null}
    {['booked', 'here', 'riding'].includes(d.state) ? <Card style={{ ...gap, paddingVertical: vsp(4) }}><Row icon="bell" title={$t('app.lift.112', 'Call 112')} sub={$t('app.lift.112_sub', 'Police, ambulance, fire. Your phone calls.')} onPress={() => { Linking.openURL('tel:112').catch(() => show($t('app.lift.no_call', 'This device can’t call. Use a phone and dial 112.'), 'err')); }} /></Card> : null}
    <LiftOrderMore order={d} show={show} reload={load} />
    {d.state === 'done' && d.driver ? <Stars id={d.id} name={d.driver.name} say={show} /> : null}
    {d.state === 'done' && tips ? <TipDoor about={d.service === 'parcel' ? 'parcel' : 'lift'} id={d.id} navigation={navigation} /> : null}
    {d.why && over ? <Card style={gap}><Text style={T.body}>{d.why}</Text></Card> : null}
    {d.state === 'ended' || d.state === 'cancelled' ? <Btn style={gap} title={$t('app.lift.search_again', 'Search again')} onPress={() => navigation.replace(d.service === 'parcel' ? 'LiftParcel' : 'LiftFind', { from: { lat: d.from.lat, lng: d.from.lng, name: d.from.name }, to: { lat: d.to.lat, lng: d.to.lng, name: d.to.name } })} /> : null}
    <View style={[wrap, gap]}>{d.canCancel ? <Btn small kind="ghost" title={$t('app.lift.cancel', 'Cancel')} disabled={busy} onPress={stop} /> : null}{d.state === 'booked' && (d.laterAt ?? d.at) < Date.now() ? <Btn small kind="ghost" title={$t('app.lift.missing', 'The driver didn’t come')} disabled={busy} onPress={missing} /> : null}{d.state === 'done' ? <Btn small kind="ghost" icon="download" title={$t('app.lift.receipt', 'Receipt')} disabled={files.busy} onPress={() => { void files.get(`/lift/orders/${e(d.id)}/receipt?format=pdf`, `${d.number}.pdf`); }} /> : null}<Btn small kind="ghost" title={$t('app.lift.wrong', 'Something is wrong')} onPress={() => navigation.navigate('ContactSupport', { subject: `${serviceName(d.service, $t)} ${d.number}` })} />{raji && home?.parts.includes('liftRaji') ? <Btn small kind="ghost" icon="chat" title={$t('app.lift.raji', 'Ask RAJI')} onPress={() => navigation.navigate('ShopHelp', { from: 'lift' })} /> : null}</View>{files.note}
    {d.steps.length > 1 ? <Card style={{ ...gap, paddingVertical: vsp(4) }}>{d.steps.map((s, i) => <Row key={i} icon={i === d.steps.length - 1 ? 'clock' : 'check'} tint={i === d.steps.length - 1 ? C.violet : C.inkSoft} title={stateWord({ state: s.to as Order['state'], service: d.service }, $t)} sub={when(s.at)} />)}</Card> : null}</Page>;
}
/** Stars for the driver, once the lift is done. The words go to our team, not to the driver. */
function Stars({ id, name, say }: { id: string; name: string; say: (m: string, k?: 'err') => void }) {
  type Mine = { mine: { stars: number; words: string } | null; choices?: Said[] }; const url = `/lift/orders/${e(id)}/stars`; const { d, put } = useLoad(() => call<Mine>('GET', url), [id]); const [n, setN] = useState(0); const [words, setWords] = useState(''); const [said, setSaid] = useState<string[]>([]); const [busy, setBusy] = useState(false);
  if (!d) return null; if (d.mine) return <Card style={gap}><Text style={bold()}>{$t('app.lift.you_gave', 'You gave {n} stars').replace('{n}', String(d.mine.stars))}</Text></Card>;
  const send = async () => { if (busy) return; setBusy(true); try { put(await call<Mine>('POST', url, { stars: n, words: words.trim(), ...(d.choices ? { said } : {}) })); } catch (x) { say(failed(x), 'err'); } finally { setBusy(false); } };
  return <Card style={gap}><Text style={bold()}>{$t('app.lift.how_was', 'How was it with {a}?').replace('{a}', name)}</Text><RateRing value={n} onPick={setN}><View style={wrap}>{[1, 2, 3, 4, 5].map(i => <Pressable key={i} onPress={() => setN(i)} accessibilityRole="button" accessibilityState={{ selected: n === i }} accessibilityLabel={$t('app.shop.n_stars', '{n} stars').replace('{n}', String(i))} style={{ width: 44, height: 44, alignItems: 'center', justifyContent: 'center' }}><SkyStars n={i <= n ? 1 : 0} of={1} size={28} /></Pressable>)}</View></RateRing>
    {n ? <>{d.choices ? <SaidPick all={d.choices} stars={n} value={said} onChange={setSaid} /> : null}<Field label={$t('app.lift.words', 'A few words, if you want')} value={words} onChangeText={setWords} maxLength={500} multiline /><Text style={T.small}>{$t('app.lift.words_note', 'Only our team reads the words. The driver sees the stars of all people together.')}</Text><Btn small style={gap} title={$t('app.lift.send_stars', 'Send')} disabled={busy} onPress={send} /></> : null}</Card>;
}

type Tip = { on: boolean; amounts: number[]; most: number | null; driver: { name: string } | null; upi: string | null; given: { amount: number; way: string } | null }; const tipUrl = (about: string, id: string) => `/lift-tips/${e(about)}/${e(id)}`;
/** The way to the tip page, drawn only when a tip can be given or was given. Never asked for before the end. */
export function TipDoor({ about, id, navigation }: { about: 'lift' | 'parcel' | 'shop'; id: string; navigation: any }) {
  const { d } = useLoad(() => call<Tip>('GET', tipUrl(about, id)).catch(() => null), [about, id]); if (!d || (!d.on && !d.given)) return null;
  return <Card style={{ ...gap, paddingVertical: vsp(4) }}><Row icon="heart" title={$t('app.lift.thanks', 'Say thank you')} sub={d.given ? $t('app.lift.tip_said', 'You said you gave {a}').replace('{a}', inr(d.given.amount)) : $t('app.lift.tip_sub', 'A tip, only if you want')} onPress={() => navigation.navigate('LiftTip', { about, id })} /></Card>;
}
/** A tip is never a must and never chosen beforehand. It goes straight to the driver; here it is only noted what the person said they gave. */
export function LiftTip({ route, navigation }: any) {
  const cash = useCash('driver');
  const about = String(route?.params?.about ?? 'lift'), id = String(route?.params?.id ?? ''); const { toast, show, busy, run } = useBusy(); const { d, put, state } = useLoad(() => call<Tip>('GET', tipUrl(about, id)), [about, id]); const [pick, setPick] = useState<number | null>(null); const [own, setOwn] = useState(''); const amount = own.trim() ? paise(own) : pick; const high = !!d?.most && amount !== null && amount > d.most;
  const note = (way: 'upi' | 'cash') => run(async () => put(await call<Tip>('POST', tipUrl(about, id), { amount, way })));
  const upi = () => run(async () => { const u = d!.upi!; await Linking.openURL(`${u}${u.includes('?') ? '&' : '?'}am=${(amount! / 100).toFixed(2)}${/[?&]cu=/.test(u) ? '' : '&cu=INR'}`); if (await confirm({ title: $t('app.lift.tip_did', 'Did you send it?'), message: $t('app.lift.tip_did_m', 'We can’t see it. Say yes only if your UPI app says it is done.'), ok: $t('app.lift.tip_yes', 'Yes, I sent it') })) put(await call<Tip>('POST', tipUrl(about, id), { amount, way: 'upi' })); });
  return <Page title={$t('app.lift.thanks', 'Say thank you')} sub={d?.driver?.name} toast={toast}>{state}{d?.given ? <Card><Text style={T.h3}>{$t('app.lift.tip_said', 'You said you gave {a}').replace('{a}', inr(d.given.amount))}</Text><Text style={T.small}>{$t('app.lift.tip_thanks', 'Thank you. All of it is the driver’s.')}</Text></Card> : d && !d.on ? <LoadState empty={$t('app.shop.part_off', 'This part is turned off.')} /> : d ? <>
    <Card><Text style={T.body}>{$t('app.lift.tip_all', 'Only if you want. All of it goes to the driver; LoopVib takes nothing.')}</Text><View style={[wrap, gap]}>{d.amounts.map(a => <Chip key={a} label={inr(a)} active={!own.trim() && pick === a} onPress={() => { setPick(a); setOwn(''); }} />)}</View><View style={gap}><Field label={$t('app.lift.tip_own', 'Another amount in rupees')} value={own} onChangeText={setOwn} keyboardType="decimal-pad" maxLength={9} /></View>{high ? <Text style={[T.small, { color: C.danger }]}>{$t('app.lift.tip_most', 'At most {a}').replace('{a}', inr(d.most))}</Text> : null}</Card>
    {d.upi ? <Btn style={gap} title={$t('app.lift.tip_upi', 'Give by UPI')} disabled={busy || !amount || high} onPress={upi} /> : null}{cash ? <Btn style={gap} kind={d.upi ? 'ghost' : 'prism'} title={$t('app.lift.tip_cash', 'I gave it in cash')} disabled={busy || !amount || high} onPress={() => note('cash')} /> : null}<Btn style={gap} kind="ghost" title={$t('app.lift.tip_no', 'No, thank you')} onPress={() => navigation.goBack()} /></> : null}</Page>;
}

/** Coming, and over. Always open: what was ordered stays to be seen when the part is off. */
export function LiftMine({ navigation }: any) {
  const { toast, busy, run } = useBusy(); const [over, setOver] = useState<'no' | 'yes'>('no'); const { d, load, put, state } = useLoad(() => api.list(over === 'yes').then(r => ({ ...r, over })), [over]); const show = d?.over === over ? d : null;
  return <Page title={$t('app.lift.mine', 'My lifts and parcels')} foot={<Dock on="trips" navigation={navigation} />} onRefresh={load} toast={toast}><Segmented options={[{ key: 'no', label: $t('app.lift.coming', 'Coming') }, { key: 'yes', label: $t('app.lift.past', 'Past') }]} value={over} onChange={setOver} style={{ marginBottom: S.md }} />{!show ? state ?? <LoadState loading /> : null}
    {show && !show.items.length ? <LoadState empty={over === 'no' ? $t('app.lift.none_now', 'Nothing is coming.') : $t('app.lift.none_past', 'Nothing yet.')} /> : null}{show?.items.map(o => <Card key={o.id} style={{ marginBottom: S.sm }}><Pressable accessibilityRole="button" onPress={() => navigation.navigate('LiftOrder', { id: o.id })}><View style={{ flexDirection: 'row', justifyContent: 'space-between', gap: S.sm }}><Text style={[bold(), { flex: 1 }]}>{orderTitle(o)}</Text>{o.price !== null ? <Text style={bold()}>{inr(o.price)}</Text> : null}</View><Text style={T.small}>{[when(o.laterAt ?? o.at), o.driver?.name, o.number].filter(Boolean).join(', ')}</Text><View style={{ marginTop: 6 }}><Tag label={stateWord(o, $t)} /></View></Pressable></Card>)}
    {show?.next ? <Btn kind="ghost" title={$t('app.lift.more', 'Show more')} disabled={busy} onPress={() => run(async () => { const r = await api.list(over === 'yes', show.next!); put({ ...r, over, items: [...show.items, ...r.items] }); })} /> : null}</Page>;
}

/** What this person wants to see. What admin has off isn't listed; the safety parts have no switch. */
export function LiftChoice({ navigation }: any) {
  const on = useSwitch('lift'); const { toast, busy, run } = useBusy(); const { d, put, state } = useLoad(() => (on ? api.home() : Promise.resolve(null)), [on]); const title = $t('app.lift.choice', 'My choice');
  const set = (k: string, v: boolean) => { if (!busy && d) run(async () => put(await api.mine(d.choices.filter(c => (c.key === k ? !v : !c.on)).map(c => c.key)))); };
  if (!on) return <Page title={title}>{off()}</Page>;
  return <Page title={title} sub={$t('app.lift.choice_sub', 'Show only what you use')} foot={<Dock on="choice" navigation={navigation} />} toast={toast}>{state}{d ? <><Card>{d.choices.map(c => <View key={c.key} style={{ marginBottom: 4 }}><ToggleRow label={c.name} value={c.on} onChange={v => set(c.key, v)} /><Text style={T.small}>{c.line}</Text></View>)}{!d.choices.length ? <Text style={T.body}>{$t('app.lift.no_choice', 'Nothing to choose here yet.')}</Text> : null}</Card>
    <Card style={{ ...gap, paddingVertical: vsp(4) }}><Row icon="lock" title={$t('app.lift.always', 'Always on')} sub={$t('app.lift.always_sub', 'Checked papers, codes, 112, receipts and reporting')} /></Card></> : null}</Page>;
}

/** vibeloop6 19 Dec (liftSplit, OFF): share the fare with up to three people by @ID; each sees their part. No money moves here. */
function SplitCard({ o, put, run }: { o: any; put: (o: any) => void; run: (f: () => Promise<void>) => void }) {
  const on = useSwitch('liftSplit'); const [ids, setIds] = useState('');
  if (!on) return null;
  const sp = o.split as { n: number; each: number | null; names: string[] } | undefined;
  const send = () => run(async () => put(await call<any>('POST', `/lift/orders/${encodeURIComponent(o.id)}/split`, { people: ids.split(/[\s,]+/).filter(Boolean).slice(0, 3) })));
  return <Card style={{ marginBottom: S.md }}><Text style={[T.h3, { marginBottom: 6 }]}>{$t('app.lift.split', 'Split the fare')}</Text>
    {sp ? <Text style={T.body}>{$t('app.lift.split_each', 'Your part: {a}. Shared with {n}.').replace('{a}', inr(sp.each)).replace('{n}', sp.names.join(', '))}</Text> : null}
    {o.side === 'person' ? <><Field label={$t('app.lift.split_who', '@IDs of up to three friends')} value={ids} onChangeText={setIds} maxLength={120} autoCapitalize="none" /><Btn small title={$t('app.lift.split_go', 'Share the fare')} onPress={send} disabled={!ids.trim()} /></> : null}
    <Text style={[T.small, { marginTop: 6 }]}>{$t('app.lift.split_note', 'Each pays the driver their own part.')}</Text></Card>;
}

/** vibeloop6 19 Dec (liftIncentive, OFF): a driver's trips towards the target LoopVib set. Shown only. */
function TargetCard() {
  const on = useSwitch('liftIncentive'); const [t, setT] = useState<any>(null);
  useEffect(() => { if (on) call<any>('GET', '/lift/incentive').then(setT).catch(() => {}); }, [on]);
  if (!on || !t?.on) return null;
  return <Card style={{ marginBottom: S.md }}><Text style={T.h3}>{$t('app.lift.target', 'Your target')}</Text>
    <Text style={T.body}>{t.reached ? $t('app.lift.target_done', 'Reached! LoopVib adds ₹{r}.').replace('{r}', String(t.rupees)) : $t('app.lift.target_left', '{d} of {n} trips in {days} days. Reach it for ₹{r}.').replace('{d}', String(t.done)).replace('{n}', String(t.trips)).replace('{days}', String(t.days)).replace('{r}', String(t.rupees))}</Text>
    <View style={{ height: 6, borderRadius: 3, backgroundColor: C.line, marginTop: 8 }}><View style={{ width: `${Math.round((t.done / t.trips) * 100)}%`, height: 6, borderRadius: 3, backgroundColor: C.violet }} /></View></Card>;
}
/** Opened without the id it shows (old link, stale back stack): says so with a way back, never loads for ever. */
export const LiftOrder = withParams(LiftOrderBody, ['id'], 'Ride');
