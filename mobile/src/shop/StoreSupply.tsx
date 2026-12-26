// The store's suppliers and stock orders (shopSuppliers, OFF) under Stock, and the return step (shopReturnPickup, OFF) on a problem. Server: shop_supply.py.
import React, { useEffect, useRef, useState } from 'react';
import { Text, View } from 'react-native';
import { Btn, Card, Chip, Field, Row, Section } from '../components/UI';
import { PhoneField } from '../components/PhoneField';
import { t as $t, useSwitch } from '../lib/config';
import { S, T } from '../theme/tokens';
import { keep } from './storeApi';
import { failed, wrap } from './storeKit';
import { newKey, toCount } from './storeRules';
import type { Problem, StoreOrder, Supplier, SupplyOrder } from './storeTypes';
import { date } from '../lib/locale';

const K = 'app.shop.supply.';
const day = (at: number) => date(new Date(at), { day: 'numeric', month: 'short' });

export function SupplyPart({ id, show }: { id: string; show: (m: string, k?: any) => void }) {
  const on = useSwitch('shopSuppliers'); const [sup, setSup] = useState<Supplier[]>([]), [orders, setOrders] = useState<SupplyOrder[]>([]), [busy, setBusy] = useState(false);
  const [name, setName] = useState(''), [phone, setPhone] = useState(''), [pick, setPick] = useState(''), [sku, setSku] = useState(''), [qty, setQty] = useState(''), [came, setCame] = useState<Record<string, string>>({});
  const key = useRef(newKey());
  const run = async (f: () => Promise<void>) => { if (busy) return; setBusy(true); try { await f(); } catch (e) { show(failed(e), 'err'); } finally { setBusy(false); } };
  const load = () => keep.supply(id).then(v => { setSup(v.suppliers); setOrders(v.orders); }).catch(() => {});
  useEffect(() => { if (on && id) load(); }, [on, id]);
  if (!on) return null;
  const addSupplier = () => run(async () => { if (name.trim().length < 2) throw new Error($t(K + 'name_need', 'Write the supplier’s name')); setSup((await keep.setSuppliers(id, [...sup, { name: name.trim(), phone, note: '' }])).suppliers); setName(''); setPhone(''); });
  const removeSupplier = (s: Supplier) => run(async () => setSup((await keep.setSuppliers(id, sup.filter(x => x.id !== s.id))).suppliers));
  const order = () => run(async () => { const n = toCount(qty); if (!pick || !sku.trim() || !n) throw new Error($t(K + 'order_need', 'Choose a supplier, write the SKU and how many')); await keep.supplyOrder(id, { supplier: pick, lines: [{ sku: sku.trim(), qty: n }], key: key.current }); key.current = newKey(); setSku(''); setQty(''); await load(); });
  const receive = (o: SupplyOrder) => run(async () => { const lines = o.lines.map(l => ({ sku: l.sku, qty: toCount(came[o.id + l.sku] ?? '') ?? 0 })).filter(l => l.qty > 0); if (!lines.length) throw new Error($t(K + 'came_need', 'Write how many came')); await keep.supplyReceive(id, o.id, { lines, key: newKey() }); setCame({}); await load(); show($t(K + 'counted', 'Added to your stock')); });
  const nameOf = (sid: string) => sup.find(s => s.id === sid)?.name ?? '';
  return <Section title={$t(K + 'title', 'Suppliers and stock orders')}>
    <Card>{sup.map(s => <Row key={s.id} icon="users" title={s.name} sub={s.phone || undefined} right={<Chip label={$t(K + 'remove', 'Remove')} onPress={() => removeSupplier(s)} />} />)}
      <Field label={$t(K + 'sup_name', 'Supplier name')} value={name} onChangeText={setName} maxLength={80} /><PhoneField label={$t(K + 'sup_phone', 'Supplier phone (optional)')} value={phone} onChange={setPhone} />
      <Btn small title={$t(K + 'add', 'Add supplier')} disabled={busy} onPress={addSupplier} /></Card>
    {sup.length ? <Card style={{ marginTop: S.md }}><Text style={T.h3}>{$t(K + 'new_order', 'Order stock')}</Text><View style={[wrap, { marginVertical: S.sm }]}>{sup.map(s => <Chip key={s.id} label={s.name} active={pick === s.id} onPress={() => setPick(s.id!)} />)}</View>
      <Field label={$t(K + 'sku', 'Product SKU')} value={sku} onChangeText={setSku} maxLength={60} /><Field label={$t(K + 'qty', 'How many?')} value={qty} onChangeText={setQty} keyboardType="number-pad" />
      <Btn small title={$t(K + 'send', 'Save the order')} disabled={busy} onPress={order} /></Card> : null}
    {orders.map(o => <Card key={o.id} style={{ marginTop: S.md }}><Text style={T.h3}>{nameOf(o.supplier)} · {day(o.at)}</Text><Text style={T.small}>{o.state === 'open' ? $t(K + 's_open', 'Waiting') : o.state === 'received' ? $t(K + 's_received', 'All came') : $t(K + 's_cancelled', 'Cancelled')}</Text>
      {o.lines.map(l => <View key={l.sku} style={{ flexDirection: 'row', alignItems: 'center', gap: S.md }}><Text style={[T.body, { flex: 1 }]}>{l.sku}: {l.came}/{l.qty}</Text>{o.state === 'open' && l.came < l.qty ? <View style={{ width: 120 }}><Field label={$t(K + 'came', 'Came now')} value={came[o.id + l.sku] ?? ''} onChangeText={x => setCame(c => ({ ...c, [o.id + l.sku]: x }))} keyboardType="number-pad" /></View> : null}</View>)}
      {o.state === 'open' ? <View style={[wrap, { marginTop: S.sm }]}><Btn small title={$t(K + 'receive', 'Count it in')} disabled={busy} onPress={() => receive(o)} /><Btn small kind="ghost" title={$t(K + 'cancel', 'Cancel order')} disabled={busy} onPress={() => run(async () => { await keep.supplyCancel(id, o.id); await load(); })} /></View> : null}</Card>)}
  </Section>;
}

const HOW = () => ({ buyer_brings: $t(K + 'h_brings', 'Buyer brings it'), store_collects: $t(K + 'h_collect', 'We collect it'), courier: $t(K + 'h_courier', 'A courier collects it') });

export function ReturnStep({ id, part, p, busy, run, done }: { id: string; part: string; p: Problem; busy: boolean; run: (f: () => Promise<void>) => void; done: (o: StoreOrder | null) => void }) {
  const on = useSwitch('shopReturnPickup');
  if (!on || p.state !== 'agreed' || !p.lineId) return null;
  const b = p.comesBack;
  if (b?.came) return <Text style={[T.small, { marginTop: S.sm }]}>{b.fine ? $t(K + 'back_fine', 'The product is back and on the shelf again.') : $t(K + 'back_bad', 'The product is back. It was not put on the shelf.')}</Text>;
  return <View style={{ marginTop: S.sm }}><Text style={T.small}>{b?.how ? HOW()[b.how] : $t(K + 'how', 'How does the product come back?')}</Text>
    <View style={[wrap, { marginTop: S.sm }]}>{(Object.keys(HOW()) as ('buyer_brings' | 'store_collects' | 'courier')[]).map(h => <Chip key={h} label={HOW()[h]} active={b?.how === h} onPress={() => run(async () => { await keep.returnPickup(id, part, p.id, { how: h }); done(null); })} />)}</View>
    <View style={[wrap, { marginTop: S.sm }]}><Btn small title={$t(K + 'came_fine', 'It came back, fine')} disabled={busy} onPress={() => run(async () => { await keep.returnCame(id, part, p.id, { fine: true, key: newKey() }); done(null); })} /><Btn small kind="ghost" title={$t(K + 'came_bad', 'It came back damaged')} disabled={busy} onPress={() => run(async () => { await keep.returnCame(id, part, p.id, { fine: false, key: newKey() }); done(null); })} /></View></View>;
}
