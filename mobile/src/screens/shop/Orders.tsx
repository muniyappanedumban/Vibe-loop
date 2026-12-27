import { sayWith } from '../../lib/sayWith';
import { AskFrom } from '../../shop/StoreFrom';
import { ShopHeader as Header } from './bits';
import { linkInk } from '../../lib/linkInk';
import { SwapAnswer } from '../../shop/Missing';
import { DuelDoor, OrderDoors } from '../../components/engines/live27/shop';
// The shop, after buying: my orders, one order with its steps, collecting with a code, something wrong, and the bill (features.shop, OFF).
import { call } from '../../lib/api';
import { vfs, vsp } from '../../theme/tokens';
import { OrderNumber, OrderTimes } from '../../components/OrderTimes';
import { Heard } from '../../shop/Heard';      // leadDoors (OFF): how did you find this store, once
import { PartRing } from '../../shop/ShopLook';
import { timeNames } from '../../shop/timeNames';
import { TipDoor } from '../Lift';
import React, { useEffect, useRef, useState } from 'react';
import QRCode from 'react-native-qrcode-svg';
import { Text, View } from 'react-native';
import { C, S, T } from '../../theme/tokens';
import { Btn, Card, Chip, Choices, Field, LoadState, Row, useToast } from '../../components/UI';
import { Icon } from '../../components/Icon';
import { confirm } from '../../lib/dialog';
import { PaperFiles, billOf } from '../../shop/PaperFiles';
import { clockTime, date, dateTime, inr } from '../../lib/locale';
import { openLinkSafely } from '../../lib/linkSafety';
import { stateWord as oneTapWord, total, type OneTapOrder } from '../../lib/onetapRules';
import { pickMedia } from '../../lib/media';
import { uploadMedia } from '../../lib/uploads';
import { t as $t, useConfig, useFeature, useSwitch } from '../../lib/config';
import { nextStep } from '../../lib/nextStep';
import { useMoneyLook } from '../../lib/moneyLook';
import { gamesOn } from '../../lib/games';
import { canAskStaff, LEFT, payWord, refundLine, stateWord, ownFits, stepsOf, stepWord } from '../../shop/rules';
import { shop, usePart } from '../../shop/api';
import { waitFor } from '../../shop/WaitingOrder';
import { BuyerPackets } from '../../shop/Packets';
import { waitingPart } from '../../shop/waitRules';
import { openPaymentResult } from '../Payments';
import type { Order, OrderPart, RefundStep } from '../../shop/types';
import { askShop, bold, Costs, failed, gap, head, needsSize, Pic, putLine, ShopPage, useLoad, wrap } from './bits';

type Show = 'all' | 'coming' | 'done' | 'returned';
export function ShopOrders({ route, navigation }: any) {
  const help = route?.params?.help === true; const [show, setShow] = useState<Show>('all'); const [q, setQ] = useState(''); const [d, setD] = useState<{ items: Order[]; next: string | null } | null>(null); const [err, setErr] = useState<string | null>(null); const [busy, setBusy] = useState(false); const n = useRef(0);
  // Orders and rides of our own apps (the OneTap list): in the same list, with a filter. Without an answer only these rows are missing.
  const joined = useSwitch('oneTapOrders'); const [own, setOwn] = useState<(OneTapOrder & { name: string })[]>([]); const [src, setSrc] = useState('all');
  const loadOwn = () => { if (joined) shop.ownOrders().then(setOwn).catch(() => {}); else setOwn([]); };
  useEffect(() => { loadOwn(); return navigation.addListener?.('focus', loadOwn); }, [joined]);      // eslint-disable-line react-hooks/exhaustive-deps
  const from = [...new Map(own.map(o => [o.app, o.name]))]; const theirs = help || show !== 'all' ? [] : own.filter(o => (src === 'all' || src === o.app) && ownFits(o, q));
  const load = async (more = false) => { const me = ++n.current; setErr(null); setBusy(true); try { const r = await shop.orders(show, q, more ? d?.next : null); if (me === n.current) setD(more && d ? { ...r, items: [...d.items, ...r.items] } : r); } catch (e) { if (me === n.current) setErr(failed(e)); } finally { if (me === n.current) setBusy(false); } };
  useEffect(() => { const t = setTimeout(() => load(), q ? 350 : 0); return () => { clearTimeout(t); n.current++; }; }, [show, q]);      // eslint-disable-line react-hooks/exhaustive-deps
  useEffect(() => navigation.addListener?.('focus', () => load()), [show, q]);      // eslint-disable-line react-hooks/exhaustive-deps
  return <ShopPage kept bar onRefresh={() => load()} onEndReached={() => { if (d?.next && !busy) load(true); }}><Header title={$t("app.screens.shop.Orders.my_orders", "My orders")} sub={help ? $t('app.shop.help_which', 'Which order is it about?') : undefined} />
    <Field placeholder={$t("app.screens.shop.Orders.search_my_orders", "Search my orders")} value={q} onChangeText={setQ} maxLength={60} />
    <View style={{ marginBottom: S.md }}><Choices<Show> value={show} onChange={k => { setD(null); setShow(k); }} options={[{ key: 'all', label: $t('app.shop.o_all', 'All') }, { key: 'coming', label: $t('app.shop.o_coming', 'Coming') }, { key: 'done', label: $t('app.shop.o_done', 'Done') }, { key: 'returned', label: $t('app.shop.o_returned', 'Returned') }]} /></View>
    {from.length && show === 'all' && !help ? <View style={[wrap, { marginBottom: S.md }]}>{[['all', $t('app.shop.o_all', 'All')], ['loopvib', 'LoopVib'], ...from].map(([k, l]) => <Chip key={k} label={l} active={src === k} onPress={() => setSrc(k)} />)}</View> : null}
    {theirs.map(o => <Card key={o.id} style={{ marginBottom: S.sm }} onPress={() => navigation.navigate('OneTap')}><View style={{ flexDirection: 'row', justifyContent: 'space-between', gap: S.sm }}><Text style={T.small}>{[o.ref, date(o.at)].filter(Boolean).join(', ')}</Text><Text style={bold()}>{total(o)}</Text></View>
      <View style={{ flexDirection: 'row', gap: S.md, alignItems: 'center', marginTop: S.sm }}><View style={{ flex: 1, minWidth: 0 }}><Text numberOfLines={1} style={bold()}>{o.name}</Text>{o.text ? <Text numberOfLines={2} style={T.small}>{o.text}</Text> : null}</View><Text style={{ color: linkInk(), fontWeight: '700', fontSize: vfs(13), maxWidth: 140, textAlign: 'right' }}>{oneTapWord(o.state)}</Text></View></Card>)}
    {src !== 'all' && src !== 'loopvib' ? null : err ? <LoadState err={err} onRetry={() => load()} /> : !d ? <LoadState loading /> : !d.items.length && !theirs.length ? <LoadState empty={$t('app.shop.no_orders', 'No orders here.')} {...(show === 'all' && !q.trim() ? nextStep({ route: 'ShopHome', title: $t('app.next.shop', 'Look in the shop') }) : { action: $t('app.next.all', 'Show all'), onAction: () => { setD(null); setQ(''); setShow('all'); } })} /> : null}
    {(src === 'all' || src === 'loopvib' ? d?.items : [])?.map(o => <Card key={o.id} style={{ marginBottom: S.sm }} onPress={() => navigation.navigate('ShopOrder', { id: o.id })}>
      <View style={{ flexDirection: 'row', justifyContent: 'space-between', gap: S.sm }}><Text style={T.small}>{o.number}, {date(o.at)}</Text><Text style={bold()}>{inr(o.total)}</Text></View>
      {o.parts.map(p => <View key={p.id} style={{ flexDirection: 'row', gap: S.md, alignItems: 'center', marginTop: S.sm }}><PartRing done={LEFT.includes(p.state) ? 0 : stepsOf(p).filter(x => x.at !== null).length} of={o.way === 'outside' ? 0 : stepsOf(p).length}><Pic uri={p.lines[0]?.picture ?? null} size={48} /></PartRing><View style={{ flex: 1, minWidth: 0 }}><Text numberOfLines={1} style={bold()}>{p.lines.map(l => l.name).join(', ')}</Text><Text style={T.small}>{p.store.name}</Text></View><Text style={{ color: LEFT.includes(p.state) ? C.inkSoft : C.violet, fontWeight: '700', fontSize: vfs(13), maxWidth: 110, textAlign: 'right' }}>{o.way === 'outside' ? $t('app.shop.their_page', 'Their page') : stateWord(p.state, $t, !!p.collect)}</Text></View>)}
    </Card>)}
    {busy && d ? <Text style={T.small}>{$t("app.screens.shop.Orders.loading", "Loading…")}</Text> : null}
  </ShopPage>;
}

function Steps({ p }: { p: OrderPart }) {
  const loop = useSwitch('loopLook'), all = stepsOf(p), now = all.reduce((k, s, i) => (s.at ? i : k), -1), d = loop ? 38 : 22;      // LoopVib look: bigger rounds, the step it stands at in yellow
  return <View style={gap}>{all.map((s, i) => <View key={`${s.state}${i}`} accessible accessibilityLabel={`${stepWord(s, $t, !!p.collect)}${s.at ? `, ${dateTime(s.at)}` : `, ${$t('app.shop.not_yet', 'not yet')}`}`} style={{ flexDirection: 'row', gap: S.md }}>
    <View style={{ alignItems: 'center' }}><View style={{ width: d, height: d, borderRadius: d / 2, borderWidth: loop ? 0 : 2, borderColor: C.violet, backgroundColor: loop && i === now && i < all.length - 1 && !LEFT.includes(s.state) ? '#FFB21E' : s.at ? C.violet : loop ? C.line : 'transparent', alignItems: 'center', justifyContent: 'center' }}>{loop && !LEFT.includes(s.state) && (!s.at || i === now && i < all.length - 1) ? <Text style={{ color: s.at ? '#1C1200' : C.ink, fontWeight: '800' }}>{i + 1}</Text> : s.at ? <Icon name={LEFT.includes(s.state) ? 'close' : 'check'} size={loop ? 18 : 12} color={C.bg} /> : null}</View>{i < all.length - 1 ? <View style={{ width: 2, flex: 1, minHeight: 16, backgroundColor: all[i + 1].at ? C.violet : C.line }} /> : null}</View>
    <View style={{ paddingBottom: S.md, flex: 1 }}><Text style={{ color: s.at ? C.ink : C.inkSoft, fontWeight: s.at ? '700' : '500' }}>{stepWord(s, $t, !!p.collect)}</Text>{s.at ? <Text style={T.small}>{dateTime(s.at)}{s.why ? `. ${s.why}` : ''}</Text> : null}{s.state === 'accepted' && p.making ? <Text accessibilityLiveRegion="polite" style={[T.small, { color: C.ink }]}>{(p.making.ready ? $t('app.shop.made_ready', 'The kitchen is ready, {t}') : $t('app.shop.being_made', 'Being made since {t}')).replace('{t}', clockTime(new Date(p.making.ready ?? p.making.from)))}</Text> : null}</View></View>)}</View>;
}
/** shopRefundSteps (OFF): each money back of a part, step by step, from the server's own refund state. */
function RefundSteps({ rs }: { rs: RefundStep[] }) {
  return <>{rs.map((r, k) => { const all = refundLine(r, $t); return <View key={k} style={{ ...gap, borderWidth: 1, borderColor: C.line, borderRadius: 16, padding: S.md }}>
    <Text style={bold()}>{$t('app.shop.rf_title', 'Money back: {p}').replace('{p}', inr(r.amount))}</Text>
    <View style={{ marginTop: S.sm }}>{all.map((s, i) => <View key={i} accessible accessibilityLabel={`${s.word}${s.at ? `, ${dateTime(s.at)}` : s.on ? '' : `, ${$t('app.shop.not_yet', 'not yet')}`}`} style={{ flexDirection: 'row', gap: S.md }}>
      <View style={{ alignItems: 'center' }}><View style={{ width: 20, height: 20, borderRadius: 10, borderWidth: 2, borderColor: s.bad ? C.danger : C.violet, backgroundColor: s.on ? (s.bad ? C.danger : C.violet) : 'transparent', alignItems: 'center', justifyContent: 'center' }}>{s.on ? <Icon name={s.bad ? 'close' : 'check'} size={11} color={C.bg} /> : null}</View>{i < all.length - 1 ? <View style={{ width: 2, flex: 1, minHeight: 12, backgroundColor: all[i + 1].on ? C.violet : C.line }} /> : null}</View>
      <View style={{ paddingBottom: S.sm, flex: 1 }}><Text style={{ color: s.on ? C.ink : C.inkSoft, fontWeight: s.on ? '700' : '500' }}>{s.word}</Text>{s.at ? <Text style={T.small}>{dateTime(s.at)}</Text> : null}</View></View>)}</View>
    {!r.byHand && !r.done && !r.stopped ? <Text style={T.small}>{$t('app.shop.rf_bank', 'Banks usually show it after a few working days.')}</Text> : null}</View>; })}</>;
}
const payNote = (s: string): string | null => (({ waiting: $t('app.shop.pay_waiting', 'Waiting for your payment. The shop sees the order when it is paid.'), back_all: $t('app.shop.pay_back_all', 'All of your money goes back to you.'), back_part: $t('app.shop.pay_back_part', 'Part of your money goes back to you.') } as Record<string, string>)[s] ?? null);
export function ShopOrder({ route, navigation }: any) {
  const id = String(route?.params?.id ?? ''); const { d, load, put, state } = useLoad(() => shop.order(id), [id]); const { toast, show } = useToast(); const [busy, setBusy] = useState(false);
  const games = usePart('games'), gamesAre = useConfig(x => gamesOn(x.cfg.features)); const rateStore = useSwitch('storeReviews'); const canRepeat = useSwitch('shopRepeat'), rated = useSwitch('shopReviews'), tips = useSwitch('liftTips'), split = useSwitch('orderSplit'), giftOn = useSwitch('shopGiftWrap'), refundSteps = useSwitch('shopRefundSteps'), cancelAsk = useSwitch('shopCancelAsk'); const [gift, setGift] = useState<{ wrap: boolean; note: string; hidePrice: boolean } | null>(null); const live = !!d?.parts.some(p => ['placed', 'accepted', 'packed', 'picked_up'].includes(p.state));
  useEffect(() => { if (!live) return; const t = setInterval(load, 30_000); return () => clearInterval(t); }, [live, load]);
  const run = async (fn: () => Promise<unknown>) => { if (busy) return; setBusy(true); try { await fn(); } catch (e) { show(failed(e), 'err'); load(); } finally { setBusy(false); } };
  const shareOn = useFeature('trackLinks'), ml = useMoneyLook();
  const has = (route: string) => navigation.getState?.()?.routeNames?.includes(route) === true;      // no button to a page this app doesn't have
  const cancel = (p: OrderPart) => run(async () => { if (await confirm({ title: $t('app.shop.cancel_q', 'Cancel this part?'), message: p.cancel?.paid ? [p.cancel.stays ? $t('app.cancel.now', '{a} goes back to you. {b} is kept.').replace('{a}', inr(p.cancel.back)).replace('{b}', inr(p.cancel.stays)) : $t('app.cancel.now_all', 'All {a} goes back to you.').replace('{a}', inr(p.cancel.back)), $t('app.cancel.told', 'The shop is told at once.')].join(' ') : $t('app.shop.cancel_m', 'Nothing is charged. The shop is told at once.'), ok: $t('app.shop.cancel_ok', 'Cancel it'), destructive: true })) put(await shop.cancel(id, p.id)); });
  const askCancel = (p: OrderPart) => run(async () => { if (await confirm({ title: $t('app.shop.ca_q', 'Ask the store to cancel?'), message: $t('app.shop.ca_m', 'The store has said yes already. It answers you here. If it says yes, all your money goes back.'), ok: $t('app.shop.ca_ok', 'Ask to cancel'), destructive: true })) put(await shop.askCancel(id, p.id, '')); });
  const again = (p: OrderPart) => run(async () => { for (const l of p.lines) { try { await putLine(l.productId, l.variantId ?? null, l.qty); } catch (e) { if (needsSize(e)) { navigation.navigate('ShopProduct', { id: l.productId }); return; } throw e; } } navigation.navigate('ShopCart'); });
  return <ShopPage kept onRefresh={load} toast={toast}><Header title={$t('app.shop.order', 'Order')} sub={d ? date(d.at) : undefined} />{state}{d ? <OrderNumber number={d.number} /> : null}{d ? <Heard id={d.id} /> : null}
    {d && payNote(d.payState) ? <Card style={{ marginBottom: S.md }}><Text accessibilityLiveRegion="polite" style={{ color: C.ink }}>{payNote(d.payState)}</Text>{d.payOrderId ? <View style={[wrap, gap]}><Chip icon="wallet" label={$t('app.shop.pay_open', 'Pay now')} onPress={() => openPaymentResult(d.payOrderId!)} /></View> : null}</Card> : null}
    {d ? <AskFrom order={d.id} /> : null}
    {giftOn && d && d.parts.every(p => ['placed', 'accepted'].includes(p.state)) ? <Card style={{ marginBottom: S.md }}>{gift ? <>
      <Row icon="gift" title={$t('app.shop.gift_wrap', 'Wrap it as a gift')} right={<Chip label={gift.wrap ? $t('app.shop.yes', 'Yes') : $t('app.shop.no', 'No')} active={gift.wrap} onPress={() => setGift({ ...gift, wrap: !gift.wrap })} />} />
      <Row icon="shield" title={$t('app.shop.gift_no_price', 'No price slip inside')} right={<Chip label={gift.hidePrice ? $t('app.shop.yes', 'Yes') : $t('app.shop.no', 'No')} active={gift.hidePrice} onPress={() => setGift({ ...gift, hidePrice: !gift.hidePrice })} />} />
      <Field label={$t('app.shop.gift_note', 'Gift note')} value={gift.note} onChangeText={note => setGift({ ...gift, note })} maxLength={200} multiline />
      <Btn small title={$t('app.shop.gift_save', 'Ask the store')} disabled={busy} onPress={() => run(async () => { await call('PUT', `/shop/orders/${encodeURIComponent(id)}/gift`, gift); show($t('app.shop.gift_sent', 'The store is told'), 'ok'); })} /></>
      : <Chip icon="gift" label={$t('app.shop.gift_make', 'Make it a gift')} onPress={() => run(async () => setGift(await call('GET', `/shop/orders/${encodeURIComponent(id)}/gift`)))} />}</Card> : null}
    {d?.parts.map((p, i) => <Card key={p.id} style={{ marginBottom: S.md, ...(ml?.card ?? {}) }}>
      <View style={{ flexDirection: 'row', justifyContent: 'space-between', gap: S.sm }}><Text style={[bold(), { flex: 1 }]}>{p.store.name}</Text>{d.parts.length > 1 ? <Text style={T.small}>{$t('app.shop.part_n', 'Part {a} of {b}').replace('{a}', String(i + 1)).replace('{b}', String(d.parts.length))}</Text> : null}</View>
      {p.lines.map((l, j) => <View key={j} style={{ flexDirection: 'row', gap: S.md, alignItems: 'center', marginTop: S.sm }}><Pic uri={l.picture} size={44} /><Text style={{ flex: 1, color: C.ink }}>{l.name}{l.variant ? `, ${l.variant}` : ''} × {l.qty}</Text><Text style={{ color: C.ink }}>{inr(l.price * l.qty)}</Text>{split && l.qty > 0 && ['placed', 'accepted'].includes(p.state) && p.lines.reduce((n, x) => n + x.qty, 0) > 1 ? <Chip icon="close" label={$t('app.shop.take_one_out', 'Take one out')} onPress={() => run(async () => { if (await confirm({ title: $t('app.shop.take_one_q', 'Take one {n} out?').replace('{n}', l.name), ok: $t('app.shop.take_one_ok', 'Take it out'), destructive: true })) { await call('POST', `/shop/orders/${encodeURIComponent(id)}/parts/${encodeURIComponent(p.id)}/lines/${encodeURIComponent(l.id)}/cancel`, { qty: 1 }); load(); } })} /> : null}</View>)}
      {p.lines.map(l => <SwapAnswer key={`m${l.id}`} part={p.id} line={l.id} missing={(p as any).missing} onDone={() => load()} />)}
      <BuyerPackets part={p} />
      {p.lines.map(l => { const w = (p as any).missing?.[l.id]?.swap; return w?.state === 'asked' ? <DuelDoor key={`w${l.id}`} a={l.productId} b={w.id} swap navigation={navigation} /> : null; })}
      {p.collect && !LEFT.includes(p.state) && p.state !== 'delivered' ? <View style={{ alignItems: 'center', marginTop: S.lg }}><View style={{ padding: vsp(12), backgroundColor: '#fff', borderRadius: 16 }}><QRCode value={p.collect.code} size={180} /></View><Text style={[bold(), { marginTop: S.sm }]}>{$t("app.screens.shop.Orders.show_this_at_the_counter", "Show this at the counter")}</Text><Text selectable style={T.small}>{p.collect.code}</Text>{p.collect.until ? <Text style={T.small}>{$t('app.shop.kept_until', 'Kept until {t}').replace('{t}', dateTime(p.collect.until))}</Text> : null}</View> : null}
      {d.laterAt && p.state === 'placed' ? <Text style={[{ color: C.ink }, gap]}>{$t('app.shop.later_for', 'For {t}').replace('{t}', dateTime(d.laterAt))}</Text> : null}
      {p.times ? <OrderTimes times={p.times} names={timeNames(p.service === 'collect')} style={gap} /> : null}
      {cancelAsk && p.cancelAsk && p.cancelAsk.state !== 'yes' ? <View accessibilityLiveRegion="polite" style={{ ...gap, borderWidth: 1, borderColor: p.cancelAsk.state === 'no' ? C.line : C.violet, borderRadius: 16, padding: S.md }}><Text style={bold()}>{p.cancelAsk.state === 'asked' ? $t('app.shop.ca_asked', 'Cancellation asked') : $t('app.shop.ca_no', 'The store can’t cancel it')}</Text>
        <Text style={T.small}>{p.cancelAsk.state === 'asked' ? $t('app.shop.ca_wait', 'Asked {t}. The store says yes or no. Until then the order goes on.').replace('{t}', dateTime(p.cancelAsk.at)) : [p.cancelAsk.answer, p.cancelAsk.answeredAt ? dateTime(p.cancelAsk.answeredAt) : ''].filter(Boolean).join(', ')}</Text></View> : null}
      <Steps p={p} />
      {refundSteps && p.refunds?.length ? <RefundSteps rs={p.refunds} /> : null}
      {p.photos?.length ? <View style={[wrap, gap]}>{p.photos.map(x => <View key={x.url} accessible accessibilityLabel={$t('app.shop.pack_photo', 'Photo from the shop, {t}').replace('{t}', dateTime(x.at))}><Pic uri={x.url} size={72} /></View>)}</View> : null}
      {p.driver && p.state === 'picked_up' ? <Text style={{ color: C.ink }}>{p.driver.minutes === null ? $t('app.shop.driver', '{n} is bringing it').replace('{n}', p.driver.name) : $t('app.shop.driver_m', '{n} is bringing it, about {m} minutes').replace('{n}', p.driver.name).replace('{m}', String(p.driver.minutes))}</Text> : null}
      {p.doorCode && p.state === 'picked_up' ? <View style={{ ...gap, borderWidth: 1, borderColor: C.line, borderRadius: 16, padding: S.md }}><Text style={T.small}>{$t("app.screens.shop.Orders.delivery_code_tell_it_only_at_your_door", "Delivery code. Tell it only at your door.")}</Text><Text selectable style={{ color: C.ink, fontSize: vfs(26), fontWeight: '800', letterSpacing: 4 }}>{p.doorCode}</Text></View> : null}
      {p.problem ? <View style={{ ...gap, borderWidth: 1, borderColor: C.line, borderRadius: 16, padding: S.md }}><Text style={bold()}>{WHAT().find(([k]) => k === p.problem!.what)?.[1] ?? p.problem.what}</Text><Text style={T.small}>{problemWord(p.problem.state, p.problem.byStaff)}</Text>{p.problem.answer ? <Text style={{ color: C.ink, marginTop: 4 }}>{p.problem.answer}</Text> : null}
        {p.problem.state === 'agreed' && (p.problem.back || p.problem.want === 'new') ? <Text style={[bold(), { marginTop: 4 }]}>{!p.problem.back ? $t('app.shop.pr_new', 'The shop sends you a new one.') : (p.problem.back.byHand ? $t('app.shop.pr_hand', 'You paid in cash, so the shop gives you {p} back itself.') : $t('app.shop.pr_back', '{p} goes back the way you paid.')).replace('{p}', inr(p.problem.back.amount))}</Text> : null}
        {canAskStaff(p.problem, Date.now()) ? <View style={[wrap, gap]}><Chip icon="bulb" label={$t('app.shop.ask_staff', 'Ask LoopVib staff')} onPress={() => run(async () => put(await shop.toStaff(id, p.id)))} /></View> : null}</View> : null}
      <View style={[wrap, gap]}>
        <OrderDoors order={d} p={p} navigation={navigation} />
        {p.service === 'courier' && !LEFT.includes(p.state) && has('ShopSend') ? <Chip icon="send" label={$t('app.shop.where_parcel', 'Where is it?')} onPress={() => navigation.navigate('ShopSend', { id: p.id })} /> : null}
        {p.driver && p.state !== 'delivered' && !LEFT.includes(p.state) && has('ShopTrack') ? <Chip icon="pin" label={$t('app.shop.on_map', 'See it on the map')} onPress={() => navigation.navigate('ShopTrack', { id: p.id })} /> : null}
        {shareOn && p.state !== 'delivered' && !LEFT.includes(p.state) && has('ShopTrack') ? <Chip icon="send" label={$t('app.shop.share_track', 'Share tracking')} onPress={() => navigation.navigate('ShopTrack', { id: p.id })} /> : null}
        {p.canCancel ? <Chip icon="close" label={$t("app.screens.shop.Orders.cancel", "Cancel")} onPress={() => cancel(p)} /> : null}
        {cancelAsk && p.canAskCancel ? <Chip icon="close" label={$t('app.shop.ca_ask', 'Ask to cancel')} onPress={() => askCancel(p)} /> : null}
        {p.canReport ? <Chip icon="flag" label={$t("app.screens.shop.Orders.something_wrong", "Something wrong?")} onPress={() => navigation.navigate('ShopProblem', { id, part: p.id, name: p.lines.map(l => l.name).join(', '), lines: p.lines.map(l => ({ id: l.id, name: l.name })) })} /> : null}
        {p.hasBill ? <Chip icon="copy" label={$t("app.screens.shop.Orders.bill", "Bill")} onPress={() => navigation.navigate('ShopBill', { id })} /> : null}
        {rated && p.lines.find(l => l.canReview) ? <Chip icon="star" label={$t("app.screens.shop.Orders.write_a_review", "Write a review")} onPress={() => navigation.navigate('ShopReviews', { id: p.lines.find(l => l.canReview)!.productId, name: p.lines.find(l => l.canReview)!.name, write: true })} /> : null}
        {rateStore && p.state === 'delivered' && d.way !== 'outside' ? <Chip icon="shop" label={$t('app.shop.rate.do_store', 'Rate the store')} onPress={() => navigation.navigate('ShopRatings', { about: 'store', ref: p.id })} /> : null}
        {rateStore && p.state === 'delivered' && d.way !== 'outside' && p.service !== 'collect' ? <Chip icon="send" label={$t('app.shop.rate.do_delivery', 'Rate the delivery')} onPress={() => navigation.navigate('ShopRatings', { about: 'delivery', ref: p.id })} /> : null}
        {d.way === 'loopvib' && (p.state === 'delivered' || LEFT.includes(p.state)) ? <Chip icon="redo" label={$t("app.screens.shop.Orders.order_again", "Order again")} onPress={() => again(p)} /> : null}
        {canRepeat && d.way === 'loopvib' && !LEFT.includes(p.state) ? <Chip icon="clock" label={$t('app.shop.repeat', 'Every day or week')} onPress={() => navigation.navigate('ShopRepeats', { service: p.service, lines: p.lines.map(l => ({ productId: l.productId, variantId: l.variantId ?? null, name: l.name, qty: l.qty })) })} /> : null}
        <Chip icon="chat" label={$t("app.screens.shop.Orders.ask_the_shop", "Ask the shop")} onPress={() => run(async () => { if (d.convId) navigation.navigate('ChatRoom', { id: d.convId }); else await askShop(navigation, p.store.id, p.id); })} />
      </View>{tips && p.state === 'delivered' && p.service !== 'collect' && p.service !== 'courier' ? <TipDoor about="shop" id={p.id} navigation={navigation} /> : null}</Card>)}
    {d ? <>{d.url ? <Btn title={$t("app.screens.shop.Orders.open_their_page", "Open their page")} onPress={() => { if (d.url) openLinkSafely(d.url); }} /> : null}<Text style={head()}>{$t("app.screens.shop.Orders.what_it_cost", "What it cost")}</Text><Costs costs={d.costs} total={d.total} name={$t('app.shop.total', 'Total')} /><Text style={[T.small, gap]}>{payWord(d.payWay, $t)}{d.address ? `\n${d.address.name}, ${d.address.text}, ${d.address.pin}` : ''}</Text>
      <Card style={{ ...gap, paddingVertical: vsp(4) }}>{games && gamesAre && waitingPart(d) ? <Row icon="play" title={$t('app.shop.play', 'Play while you wait')} sub={$t('app.shop.play_sub', 'Your order stays on top')} onPress={() => { waitFor(d); navigation.navigate('GamesHub'); }} /> : null}<Row icon="bulb" title={$t("app.screens.shop.Orders.get_help_from_loopvib", "Get help from LoopVib")} onPress={() => navigation.navigate('ContactSupport', { about: d.number })} /></Card></> : null}
  </ShopPage>;
}

const WHAT = (): [string, string][] => [['damaged', $t('app.shop.p_damaged', 'It is damaged')], ['wrong', $t('app.shop.p_wrong', 'Wrong product')], ['missing', $t('app.shop.p_missing', 'Something is missing')], ['spoilt', $t('app.shop.p_spoilt', 'Not fresh')], ['other', $t('app.shop.p_other', 'Something else')]];
const problemWord = (s: string, staff = false): string => staff ? (s === 'agreed' ? $t('app.shop.pr_staff_yes', 'LoopVib staff decided for you') : $t('app.shop.pr_staff_no', 'LoopVib staff decided for the shop')) : (({ open: $t('app.shop.pr_open', 'The shop has been told. It answers first.'), agreed: $t('app.shop.pr_agreed', 'The shop agreed'), refused: $t('app.shop.pr_refused', 'The shop said no'), staff: $t('app.shop.pr_staff', 'LoopVib staff are looking at it') } as Record<string, string>)[s] ?? $t('app.shop.pr_done', 'Decided'));
export function ShopProblem({ route, navigation }: any) {
  const { id, part, name, lines = [] } = route?.params ?? {}; const [line, setLine] = useState<string | null>(null); const { toast, show } = useToast(); const [what, setWhat] = useState<string | null>(null); const returns = useSwitch('shopReturns'); const [text, setText] = useState(''); const [media, setMedia] = useState<string[]>([]); const [want, setWant] = useState<'money' | 'new'>('money'); const [busy, setBusy] = useState(false);
  const run = async (fn: () => Promise<unknown>) => { if (busy) return; setBusy(true); try { await fn(); } catch (e) { show(failed(e), 'err'); } finally { setBusy(false); } };
  const photo = () => run(async () => { const m = await pickMedia('gallery', 'all'); if (m) { const u = await uploadMedia(m.uri, m.mime, m.name); setMedia(x => [...x, u.url].slice(0, 6)); } });
  return <ShopPage kept toast={toast}><Header title={$t("app.screens.shop.Orders.something_wrong", "Something wrong?")} sub={name} />
    {lines.length > 1 ? <View style={{ marginBottom: S.md }}><Text style={bold()}>{$t('app.shop.which_one', 'Which product?')}</Text><View style={[wrap, gap]}>{lines.map((l: { id: string; name: string }) => <Chip key={l.id} label={l.name} active={line === l.id} onPress={() => setLine(x => (x === l.id ? null : l.id))} />)}</View></View> : null}
    <Card style={{ paddingVertical: vsp(4) }}>{[...WHAT(), ...(returns ? [['unwanted', $t('app.shop.p_unwanted', 'I changed my mind')], ['size', $t('app.shop.p_size', 'Wrong size')]] as [string, string][] : [])].map(([k, l]) => <Row key={k} icon={what === k ? 'check' : 'flag'} title={l} onPress={() => setWhat(k)} right={what === k ? <Text style={{ color: linkInk(), fontWeight: '700' }}>{$t("app.screens.shop.Orders.chosen", "Chosen")}</Text> : <View />} />)}</Card>
    <View style={gap}><Field label={$t("app.screens.shop.Orders.tell_the_shop_what_happened", "Tell the shop what happened")} value={text} onChangeText={setText} multiline maxLength={1000} /></View>
    <View style={wrap}>{media.map((u, i) => <Chip key={u} icon="image" label={$t('app.shop.photo_n', 'Photo {n}, take out').replace('{n}', String(i + 1))} onPress={() => setMedia(x => x.filter(y => y !== u))} />)}{media.length < 6 ? <Btn small kind="ghost" title={$t("app.screens.shop.Orders.add_a_photo_or_video", "Add a photo or video")} disabled={busy} onPress={photo} /> : null}</View>
    <Text style={head()}>{$t("app.screens.shop.Orders.i_want", "I want")}</Text><Choices value={want} onChange={setWant} options={[{ key: 'money', label: $t('app.shop.want_money', 'My money back') }, { key: 'new', label: $t('app.shop.want_new', 'A new one') }]} />
    <Text style={[T.small, gap]}>{$t("app.screens.shop.Orders.the_shop_answers_first_if_you_don_t_agre", "The shop answers first. If you don’t agree, LoopVib staff decide.")}</Text>
    <Btn style={gap} title={$t("app.screens.shop.Orders.send", "Send")} disabled={busy || !what || (what === 'other' && !text.trim()) || ((what === 'unwanted' || what === 'size') && !line)} onPress={() => run(async () => { await shop.problem(String(id), String(part), { what: what!, text: text.trim(), media, want, ...(line ? { lineId: line } : null) }); navigation.goBack(); })} /></ShopPage>;
}

/** Every bill of the order: each store's own, LoopVib's for its fee, and a credit note when money went back. */
export function ShopBill({ route }: any) {
  const { id } = route?.params ?? {}; const { d, load, state } = useLoad(() => shop.bill(String(id)), [id]); const { toast, show } = useToast();
  return <ShopPage kept onRefresh={load} toast={toast}><Header title={$t("app.screens.shop.Orders.bill", "Bill")} sub={d?.order} />{state}
    {d ? <>{d.papers.map((p, n) => <Card key={`${p.number}${n}`} style={{ gap: 8, marginBottom: S.md }}><Text style={bold()}>{p.title}</Text><Text style={T.small}>{p.number}, {date(p.at)}</Text>
        {p.lines.map((l, i) => <View key={i}><View style={{ flexDirection: 'row', justifyContent: 'space-between', gap: S.md }}><Text style={{ color: C.ink, flex: 1 }}>{l.name} × {l.qty}</Text><Text style={{ color: C.ink }}>{inr(l.amount)}</Text></View>{l.off > 0 ? <Text style={T.small}>{$t('app.shop.bill_off', '{a} less {b} offer').replace('{a}', inr(l.full)).replace('{b}', inr(l.off))}</Text> : null}</View>)}
        {p.offers?.map((o, i) => <Text key={`o${i}`} style={T.small}>{`${o.name}: −${inr(o.off)}, ${o.who}`}</Text>)}
        <View style={{ flexDirection: 'row', justifyContent: 'space-between', gap: S.md, borderTopWidth: 1, borderTopColor: C.line, paddingTop: vsp(8) }}><View style={{ flex: 1 }}><Text style={bold()}>{p.credit ? $t('app.shop.bill_back', 'Goes back to you') : $t('app.shop.total', 'Total')}</Text>{p.tax > 0 ? <Text style={T.small}>{$t('app.shop.bill_before', 'Before GST: {t}').replace('{t}', inr(p.total - p.tax))}</Text> : null}{p.tax > 0 ? <Text style={T.small}>{$t('app.shop.bill_gst', 'GST in it: {t}').replace('{t}', inr(p.tax))}</Text> : null}</View><Text style={bold()}>{inr(p.total)}</Text></View>
        <Text style={T.small}>{sayWith($t('app.screens.shop.Orders.sold_by', "Sold by {x}"), p.gstin ? `${p.soldBy}, GST ${p.gstin}` : p.soldBy)}</Text>{p.test ? <Text style={T.small}>{$t('app.shop.bill_test', 'Test payment. Not a real bill.')}</Text> : null}</Card>)}
      <Text style={T.small}>{$t("app.screens.shop.Orders.paid_with", "Paid with")}: {payWord(d.payWay, $t)}</Text>
      <View style={gap}><PaperFiles path={billOf({ order: String(id) })} name={d.order} show={show} /></View></> : null}</ShopPage>;
}
