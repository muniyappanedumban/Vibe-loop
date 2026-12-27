// Quick-delivery hubs (shopHubs, OFF; server: shop_hubs.py): a branch keeps its own stock for quick orders near it, and stock moves between the main store and its hubs.
import React, { useState } from 'react';
import { Text, View } from 'react-native';
import { Btn, Card, Chip, Field, Section, ToggleRow } from '../components/UI';
import { call } from '../lib/api';
import { t as $t, useSwitch } from '../lib/config';
import { S, T } from '../theme/tokens';
import { keep } from './storeApi';
import { failed, useLoad, wrap } from './storeKit';
import { hubsFor, isHub, newKey, toCount } from './storeRules';
import type { MyStore } from './storeTypes';

const K = 'app.shop.hub.';
export function HubCard({ store, show, again }: { store: MyStore; show: (m: string, k?: any) => void; again: () => void }) {
  const on = useSwitch('shopHubs') && store.role === 'owner'; const l = useLoad(on ? () => keep.mine() : null, [on, store.id, isHub(store)]);
  const [to, setTo] = useState(''), [sku, setSku] = useState(''), [qty, setQty] = useState(''), [key, setKey] = useState(newKey), [busy, setBusy] = useState(false); if (!on) return null;
  const near = hubsFor(store, l.v?.items ?? []), target = near.find(x => x.id === to) ?? (near.length === 1 ? near[0] : undefined), n = toCount(qty); if (!store.parentId && !near.length) return null;
  const run = async (f: () => Promise<void>) => { if (busy) return; setBusy(true); try { await f(); } catch (e) { show(failed(e), 'err'); } finally { setBusy(false); } }; const at = `/shop/stores/${encodeURIComponent(store.id)}`;
  return <Section title={$t(K + 'title', 'Quick-delivery hub')}><Card>
    {store.parentId ? <><ToggleRow label={$t(K + 'is', 'This branch is a hub')} value={isHub(store)} onChange={v => { run(async () => { await call('PUT', `${at}/hub`, { on: v }); again(); }); }} /><Text style={T.small}>{$t(K + 'is_note', 'Quick orders near it are packed here when it has enough of everything.')}</Text></> : null}
    {near.length ? <View style={{ marginTop: S.md }}><Text style={T.h3}>{$t(K + 'move', 'Move stock from here')}</Text>{near.length > 1 ? <View style={[wrap, { marginVertical: S.sm }]}>{near.map(x => <Chip key={x.id} label={x.name} active={target?.id === x.id} onPress={() => setTo(x.id)} />)}</View> : <Text style={T.small}>{near[0].name}</Text>}
      <Field label={$t(K + 'sku', 'Product code (SKU), the same in both stores')} value={sku} onChangeText={setSku} autoCapitalize="none" maxLength={60} /><Field label={$t(K + 'qty', 'How many?')} value={qty} onChangeText={v => setQty(v.replace(/\D/g, '').slice(0, 6))} keyboardType="number-pad" />
      <Btn small style={{ alignSelf: 'flex-start', marginTop: S.sm }} title={$t(K + 'go', 'Move it')} disabled={busy || !target || !sku.trim() || !n} onPress={() => run(async () => { await call('POST', `${at}/hub-move`, { to: target!.id, sku: sku.trim(), qty: n, key }); setKey(newKey()); setQty(''); setSku(''); show($t(K + 'moved', 'Moved to {name}').replace('{name}', target!.name)); })} /></View> : null}</Card></Section>;
}
