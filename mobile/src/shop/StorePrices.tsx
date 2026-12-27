// All prices of a store at once, and honest prices (shop_price_many.py; shopPriceMany, OFF; owner 27 Dec, package page vendor.tsx). The lowest price of 30 days is counted by the server from real changes; nobody types it.
import React, { useState } from 'react';
import { Text, View } from 'react-native';
import { Btn, Card, Chip, Field, useToast } from '../components/UI';
import { t as $t, useSwitch } from '../lib/config';
import { inr } from '../lib/locale';
import { C, S, T } from '../theme/tokens';
import { keep } from './storeApi';
import { Frame, Off, Pic, Wait, failed, useLoad, useStore, wrap } from './storeKit';
import { barsOf, newKey } from './storeRules';
import type { PricePlan } from './storeTypes';

const K = 'app.shop.store.';
export function ShopStorePrices({ route }: any) {
  const id = String(route?.params?.id ?? ''), on = useSwitch('shopPriceMany'), { store } = useStore(id), title = $t(K + 'pm_title', 'Prices'); const l = useLoad(id && on ? () => keep.prices(id) : null, [id, on]); const { toast, show } = useToast();
  const [pc, setPc] = useState(''), [plan, setPlan] = useState<PricePlan | null>(null), [key, setKey] = useState(newKey), [busy, setBusy] = useState(false);
  if (!on) return <Off title={title} />;
  const v = l.v, n = Number(pc) || 0, put = (x: string) => { setPc(x); setPlan(null); };
  const run = async (f: () => Promise<void>) => { if (busy) return; setBusy(true); try { await f(); } catch (e: any) { if (e?.status === 409) setPlan(null); show(failed(e), 'err'); } finally { setBusy(false); } };
  const look = () => run(async () => setPlan(await keep.pricesChange(id, { percent: n, key })));
  const change = () => run(async () => { const r = await keep.pricesChange(id, { percent: n, key, seen: plan!.seen }); put(''); setKey(newKey()); l.load(); show($t(K + 'pm_done', 'Prices changed: {n}').replace('{n}', String(r.n))); });
  const back = () => run(async () => { const r = await keep.pricesUndo(id); l.load(); show($t(K + 'pm_undone', 'Put back: {n}').replace('{n}', String(r.n))); });
  return <View style={{ flex: 1 }}><Frame id={id} page="ShopStorePrices" store={store} title={title} sub={store?.name}><Wait v={v} err={l.err} load={l.load} />{v ? <>
    <Card><Text style={T.h3}>{$t(K + 'pm_all', 'All prices at once')}</Text><Text style={T.small}>{$t(K + 'pm_note', 'Open orders keep the old price. No price goes over the printed price (MRP).')}</Text>
      <View style={[wrap, { marginTop: S.md }]}>{[-20, -10, -5, 5, 10, 20].map(x => <Chip key={x} label={`${x > 0 ? '+' : '−'}${Math.abs(x)}%`} active={n === x} onPress={() => put(String(x))} />)}</View>
      <Field label={$t(K + 'pm_pc', 'Change in percent, −50 to 50')} value={pc} onChangeText={x => put(x.replace('−', '-').replace(/(?!^-)[^\d]/g, '').slice(0, 3))} maxLength={3} />
      {!plan ? <Btn small style={{ marginTop: S.md, alignSelf: 'flex-start' }} title={$t(K + 'pm_look', 'Show me first')} disabled={busy || !n || Math.abs(n) > 50} onPress={look} />
        : <View style={{ marginTop: S.md, gap: S.xs }}>{plan.items?.map(x => <View key={x.productId + x.variantId} style={{ flexDirection: 'row', gap: S.md }}><Text style={[T.body, { flex: 1 }]}>{x.name}</Text><Text style={[T.body, { fontWeight: '700' }]}>{`${inr(x.old)} → ${inr(x.new)}`}</Text></View>)}
          {plan.n > (plan.items?.length ?? 0) ? <Text style={T.small}>{$t(K + 'pm_more', '{n} prices in all').replace('{n}', String(plan.n))}</Text> : null}{plan.stays ? <Text style={[T.small, { color: C.danger }]}>{$t(K + 'pm_stay', 'These stay, they would go over the MRP: {n}').replace('{n}', (plan.stay ?? []).map(x => x.name).join(', '))}</Text> : null}
          {plan.n ? <Btn style={{ marginTop: S.sm }} title={$t(K + 'pm_go', 'Change them')} disabled={busy} onPress={change} /> : <Text style={T.body}>{$t(K + 'pm_none', 'Nothing changes.')}</Text>}</View>}
      {v.undo ? <Btn small kind="ghost" style={{ marginTop: S.md, alignSelf: 'flex-start' }} title={$t(K + 'pm_undo', 'Put the last change back ({p}%)').replace('{p}', String(v.undo.percent))} disabled={busy} onPress={back} /> : null}</Card>
    <Text style={[T.h3, { marginTop: S.lg }]}>{$t(K + 'pm_honest', 'Honest prices')}</Text><Text style={[T.small, { marginBottom: S.md }]}>{$t(K + 'pm_honest_n', 'The lowest price of the last 30 days, counted from your real prices.')}</Text>
    {v.items.map(x => <Card key={x.id} style={{ marginBottom: S.sm }}><View accessible style={{ flexDirection: 'row', gap: S.md, alignItems: 'center' }}><Pic uri={x.picture} size={52} /><Text style={[T.body, { flex: 1, fontWeight: '700' }]}>{x.name}</Text><View style={{ alignItems: 'flex-end', maxWidth: '45%' }}><Text style={[T.h3, { fontVariant: ['tabular-nums'] }]}>{inr(x.price)}</Text><Text style={[T.small, { textAlign: 'right' }]}>{$t(K + 'pm_low', 'Lowest: {p}').replace('{p}', inr(x.low))}</Text></View></View>
      {x.changes.length > 1 ? <View accessibilityElementsHidden importantForAccessibility="no-hide-descendants" style={{ flexDirection: 'row', alignItems: 'flex-end', gap: 4, height: 44, marginTop: S.sm }}>{barsOf(x.changes.map(c => c.price)).map((h, i, a) => <View key={i} style={{ flex: 1, height: h, borderRadius: 6, backgroundColor: i === a.length - 1 ? C.violet : C.violetSoft }} />)}</View> : null}</Card>)}
    {!v.items.length ? <Text style={T.body}>{$t(K + 'pm_empty', 'Products with a price stand here.')}</Text> : null}</> : null}</Frame>{toast}</View>;
}
