// The store's own day in the LoopVib look (features.loopLook; owner 27 Dec, package page vendor.tsx): open or closed as one large card, orders by step with the next step on the card, pages as tiles.
// Switch OFF: StoreHome draws what it always drew. Nothing here is a second list: the orders come from the same call as the orders page.
import React, { useEffect, useState } from 'react';
import { AppState, Pressable, StyleSheet, Text, View } from 'react-native';
import { Btn, Card, Chip, LoadState, Tag } from '../components/UI';
import { Icon, type IconName } from '../components/Icon';
import { LoopPrint } from '../engines/LoopPrint';
import { online } from '../lib/api';
import { t as $t } from '../lib/config';
import { dateTime, inr } from '../lib/locale';
import { C, S, T, vfs, vsp } from '../theme/tokens';
import { keep } from './storeApi';
import { SERVICE } from './StoreOpen';
import { Pic, failed, useLoad, wrap } from './storeKit';
import { PART_WORD, STEP_OF, groundOf, leftMin, newKey, steps } from './storeRules';
import type { MyStore, PartState, StoreOrder } from './storeTypes';

const K = 'app.shop.store.', INK = '#0A0F1E', GOLD = '#FFB21E';
const PW = (s: PartState) => $t(K + 'ps_' + s, PART_WORD[s]);
const when = (t: number) => dateTime(new Date(t), { day: 'numeric', month: 'short', hour: 'numeric', minute: '2-digit' });
const what = (o: StoreOrder) => o.lines.map(l => `${l.qty} × ${l.name}${l.variant ? `, ${l.variant}` : ''}`).join(', ');

/** Open or closed in one look. `flip` is missing for people who may not open or close the store. */
export function OpenTop({ store, on, busy, flip }: { store: MyStore; on: boolean; busy: boolean; flip?: (open: boolean) => void }) {
  const live = on && store.open, ink = live ? INK : '#FFFFFF', soft = live ? '#14101C' : '#D6DCF2';
  return <View style={{ borderRadius: 28, overflow: 'hidden', padding: S.lg, gap: S.md, marginBottom: S.md, backgroundColor: live ? groundOf(store.kind) : INK }}>
    <View pointerEvents="none" style={[StyleSheet.absoluteFill, { opacity: 0.18 }]} accessibilityElementsHidden importantForAccessibility="no-hide-descendants"><LoopPrint who={store.name} cols={9} rows={6} /></View>
    <View style={{ flexDirection: 'row', alignItems: 'center', gap: S.md }}><Pic uri={store.logo} size={54} /><View style={{ flex: 1, minWidth: 0 }}>
      <Text accessibilityRole="header" style={{ color: ink, fontSize: vfs(25), fontWeight: '800' }}>{live ? $t(K + 'you_open', 'You are open') : $t(K + 'you_closed', 'You are closed')}</Text>
      <Text style={{ color: soft, fontSize: vfs(14) }}>{on ? store.open ? $t(K + 'taking_yes', 'People can order now.') : $t(K + 'taking_shut', 'Outside your opening hours. People see when you open.') : $t(K + 'taking_no', 'No new orders. The ones you have go on.')}</Text></View></View>
    {flip ? <Btn title={on ? $t(K + 'close_now', 'Close for now') : $t(K + 'open_now', 'Open the store')} disabled={busy} onPress={() => flip(!on)} /> : null}</View>;
}

/** One order in a list, on the orders page and on Today. `next`: does the step that needs no photo, code or reason. */
export function OrderLine({ o, onPress, look, next, busy }: { o: StoreOrder; onPress: () => void; look: boolean; next?: (to: PartState) => void; busy?: boolean }) {
  const m = o.state === 'placed' ? leftMin(o.answerBy) : null, step = look && next ? steps(o).find(s => s.kind === 'main') : undefined, Line: React.ComponentType<any> = step ? Pressable : View;      // without a button of its own the whole card is the button
  return <Card holds style={[{ marginBottom: S.sm }, look && o.state === 'placed' ? { borderWidth: 3, borderColor: GOLD } : null] as any} onPress={step ? undefined : onPress}><Line {...(step ? { accessibilityRole: 'button' as const, onPress } : {})} style={{ flexDirection: 'row', gap: S.md, alignItems: 'center' }}><Pic uri={o.lines[0]?.picture} size={look ? 62 : 52} />
    <View style={{ flex: 1 }}><Text style={[T.body, { fontWeight: '700' }]} numberOfLines={2}>{what(o)}</Text><Text style={T.small} numberOfLines={2}>{[o.number, SERVICE(o.service)[0], when(o.laterAt ?? o.at)].join(' · ')}</Text>{m != null ? <Text style={[T.small, { color: m < 2 ? C.danger : C.violet, fontWeight: '700' }]}>{m ? $t(K + 'answer_in', 'Answer within {n} min').replace('{n}', String(m)) : $t(K + 'time_over', 'The time to answer is over')}</Text> : null}</View>
    <View style={{ alignItems: 'flex-end', gap: 4 }}><Text style={[look ? T.h3 : T.body, { fontWeight: '700' }]}>{inr(o.total)}</Text>{o.street ? <Text style={T.small}>{$t(K + 'street_orders', 'Street {r}, orders: {n}').replace('{r}', o.street.run).replace('{n}', String(o.street.orders))}</Text> : null}<Tag label={o.cancelAsk?.state === 'asked' && o.state === 'accepted' ? $t(K + 'ca_tag', 'Asks to cancel') : PW(o.state)} /></View></Line>
    {step ? <Btn small style={{ marginTop: S.md }} title={$t(K + 'do_' + step.to, step.label)} disabled={busy} onPress={() => (step.asks ? onPress() : next!(step.to))} /> : null}</Card>;
}

const STEPS: PartState[] = ['placed', 'accepted', 'packed', 'picked_up'];
/** The orders that need a hand now, by step. A step that asks for a photo or a code opens the order. */
export function TodayOrders({ id, navigation, show, onDone }: { id: string; navigation: any; show: (s: string, kind?: 'ok' | 'err') => void; onDone: () => void }) {
  const [tab, setTab] = useState<PartState>('placed'), [busy, setBusy] = useState(false), l = useLoad(() => keep.orders(id, tab, ''), [id, tab]), c = l.v?.counts ?? {};
  useEffect(() => { const t = setInterval(() => { if (AppState.currentState === 'active') l.load(); }, 30_000), f = navigation.addListener?.('focus', l.load); return () => { clearInterval(t); f?.(); }; }, [l.load]);      // eslint-disable-line react-hooks/exhaustive-deps
  const go = async (o: StoreOrder, to: PartState) => { if (busy) return; setBusy(true); try { const x = await keep.step(id, o.id, STEP_OF[to]!, { key: newKey() }); show(PW(x.state)); l.load(); onDone(); } catch (e) { show(failed(e), 'err'); } finally { setBusy(false); } };
  const items = (l.v?.items ?? []).filter(o => o.state === tab).slice(0, 5);
  return <View style={{ marginBottom: S.md }}><View style={[wrap, { marginBottom: S.md }]}>{STEPS.map(s => <Chip key={s} label={`${PW(s)}${c[s] ? ` ${c[s]}` : ''}`} active={tab === s} onPress={() => setTab(s)} />)}</View>
    <LoadState loading={!l.v && !l.err} err={l.err} onRetry={l.load} offline={!online()} empty={l.v && !items.length ? $t(K + 'no_orders', 'No orders here.') : null} />
    {items.map(o => <OrderLine key={o.id} look o={o} busy={busy} next={to => go(o, to)} onPress={() => navigation.navigate('ShopStoreOrder', { id, part: o.id })} />)}
    {(c[tab] ?? 0) > items.length && items.length ? <Btn small kind="ghost" title={$t(K + 'orders_all', 'All orders')} onPress={() => navigation.navigate('ShopStoreOrders', { id, state: tab })} /> : null}</View>;
}

/** The pages of a store as tiles, two or more beside each other. */
export function DoorTiles({ items }: { items: { key: string; icon: IconName; name: string; sub?: string; onPress: () => void }[] }) {
  return <View style={wrap}>{items.map(x => <Pressable key={x.key} accessibilityRole="button" accessibilityLabel={[x.name, x.sub].filter(Boolean).join(', ')} onPress={x.onPress} style={{ flexGrow: 1, flexBasis: 130, minWidth: 0, minHeight: vsp(104), borderRadius: 24, padding: S.md, gap: S.sm, backgroundColor: C.surface, borderWidth: 1, borderColor: C.line, justifyContent: 'space-between' }}>
    <View style={{ width: 40, height: 40, borderRadius: 20, backgroundColor: C.violetSoft, alignItems: 'center', justifyContent: 'center' }}><Icon name={x.icon} size={20} color={C.violet} /></View>
    <View><Text style={[T.body, { fontWeight: '700' }]}>{x.name}</Text>{x.sub ? <Text style={T.small}>{x.sub}</Text> : null}</View></Pressable>)}</View>;
}
