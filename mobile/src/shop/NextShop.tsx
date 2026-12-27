// Next phase, shop lane (owner 21 Dec), every part OFF behind its own switch. Server: backend/app/next_shop.py.
// StarterPart (kiranaCatalogue) on the store's products · StoreExtras (shopCounter, groupBuy) on a store's page · CounterInbox (shopCounter) for the store
// HelperRecord (homeTrust, shopHero) on a helper's page · TripShopJobs (multiStop) under a Lift driver's own trip.
import { arrows } from '../lib/rtlRules';
import { StreetDeal } from '../components/engines/live27/shop';
import React, { useEffect, useRef, useState } from 'react';
import { Text, View } from 'react-native';
import { Btn, Card, Chip, Field, LoadError, Row, Section } from '../components/UI';
import { call } from '../lib/api';
import { rupeeText } from '../lib/applyFee';
import { t as $t, useSwitch } from '../lib/config';
import { S, T } from '../theme/tokens';
import { shop } from './api';
import { keep } from './storeApi';
import { failed, wrap } from './storeKit';
import { newKey } from './storeRules';

const K = 'app.shop.next.';
type Show = (m: string, k?: any) => void;
type Bill = { lines: { productId: string; name: string; qty: number; price: number }[]; total: number; at: number };
type Group = { id: string; productId: string; need: number; have: number; people: number; until: number; state: 'open' | 'full' | 'ended'; mine: number };
const enc = encodeURIComponent;
const useRun = (show: Show) => { const [busy, setBusy] = useState(false); return { busy, run: async (f: () => Promise<void>) => { if (busy) return; setBusy(true); try { await f(); } catch (e) { show(failed(e), 'err'); } finally { setBusy(false); } } }; };

/** 59: tick items from the admin's starter list, write your own price, add them all at once (the same check as every product). */
export function StarterPart({ id, show, onAdded }: { id: string; show: Show; onAdded?: () => void }) {
  const on = useSwitch('kiranaCatalogue'); const [open, setOpen] = useState(false); const [items, setItems] = useState<{ name: string; unit: string }[] | null>(null);
  const [price, setPrice] = useState<Record<string, string>>({}); const key = useRef(newKey()); const { busy, run } = useRun(show);
  if (!on) return null;
  const load = () => run(async () => { setItems((await call<{ items: { name: string; unit: string }[] }>('GET', `/shop/stores/${enc(id)}/starter-list`)).items); setOpen(true); });
  const picked = (items ?? []).filter(i => Number(price[i.name]) > 0);
  const add = () => run(async () => {
    const r = await keep.many(id, picked.map(i => ({ name: i.unit ? `${i.name} ${i.unit}` : i.name, price: Math.round(Number(price[i.name]) * 100) }) as any), key.current);
    const n = r.items.filter(x => x.ok).length; key.current = newKey(); setPrice({}); show($t(K + 'added', '{n} added. Staff may look at them first.').replace('{n}', String(n))); setItems(null); setOpen(false); onAdded?.();
  });
  return <Card style={{ marginBottom: S.md }}>
    <Row icon="layers" title={$t(K + 'starter', 'Add from the starter list')} sub={$t(K + 'starter_sub', 'Common items. Write your own price for what you sell.')} onPress={open ? () => setOpen(false) : load} />
    {open && items ? <>{items.length ? items.slice(0, 200).map(i => <View key={i.name} style={{ flexDirection: 'row', alignItems: 'center', gap: S.sm, marginTop: S.xs }}><Text style={[T.body, { flex: 1 }]}>{i.unit ? `${i.name}, ${i.unit}` : i.name}</Text><Field label={$t(K + 'price', 'Price ₹')} value={price[i.name] ?? ''} keyboardType="decimal-pad" maxLength={8} onChangeText={v => setPrice(p => ({ ...p, [i.name]: v.replace(/[^0-9.]/g, '') }))} style={{ width: 110 }} /></View>)
      : <Text style={[T.small, { marginTop: S.sm }]}>{$t(K + 'starter_none', 'You have everything on the list already.')}</Text>}
      {items.length ? <Btn small style={{ marginTop: S.sm, alignSelf: 'flex-start' }} title={$t(K + 'add_n', 'Add {n}').replace('{n}', String(picked.length))} disabled={busy || !picked.length} onPress={add} /> : null}</> : null}
  </Card>;
}

/** 15 + 32 on a store's page, for a customer. */
export function StoreExtras({ id, navigation, show, products }: { id: string; navigation: any; show: Show; products?: { id: string; name: string }[] }) {
  const counter = useSwitch('shopCounter'), group = useSwitch('groupBuy'); const { busy, run } = useRun(show);
  const [mine, setMine] = useState<{ chat: string | null; bill: Bill | null } | null>(null); const [gs, setGs] = useState<Group[] | null>(null);
  const load = () => { if (counter) call<{ chat: string | null; bill: Bill | null }>('GET', `/shop/stores/${enc(id)}/counter`).then(setMine).catch(() => {}); if (group) call<{ items: Group[] }>('GET', `/shop/stores/${enc(id)}/group-buys`).then(r => setGs(r.items)).catch(() => {}); };
  useEffect(load, [id, counter, group]);
  if (!counter && !group) return null;
  const name = (pid: string) => products?.find(p => p.id === pid)?.name ?? $t(K + 'product', 'A product');
  const chat = () => run(async () => { const r = await call<{ chat: string }>('POST', `/shop/stores/${enc(id)}/counter`); navigation.navigate('ChatRoom', { id: r.chat }); });
  const toCart = (b: Bill) => run(async () => { for (const l of b.lines) await shop.line(l.productId, null, l.qty); show($t(K + 'in_cart', 'Put in your cart')); });
  const join = (g: Group, out = false) => run(async () => { await call('POST', `/shop/stores/${enc(id)}/group-buys/${enc(g.id)}/${out ? 'leave' : 'join'}`, out ? undefined : { qty: 1 }); load(); });
  return <Section title={$t(K + 'more_ways', 'More ways to buy')}>
    {counter ? <Card style={{ marginBottom: S.sm }}><Row icon="chat" title={$t(K + 'counter', 'Ask the store for a bill')} sub={$t(K + 'counter_sub', 'Ask in your chat with the store for a bill. You pay only when you order.')} onPress={busy ? undefined : chat} />
      {mine?.bill ? <View style={{ marginTop: S.sm }}>{mine.bill.lines.map(l => <Text key={l.productId} style={T.small}>{`${l.qty} × ${l.name}, ${rupeeText(l.price * l.qty)}`}</Text>)}<Text style={[T.h3, { marginTop: 4 }]}>{rupeeText(mine.bill.total)}</Text>
        <Btn small style={{ marginTop: S.sm, alignSelf: 'flex-start' }} title={$t(K + 'to_cart', 'Put the bill in my cart')} disabled={busy} onPress={() => toCart(mine.bill!)} /></View> : null}</Card> : null}
    {group && gs ? <Card>{gs.length ? gs.map(g => <Row key={g.id} icon="users" title={name(g.productId)} sub={g.state === 'open' ? $t(K + 'g_open', '{a} of {b} so far').replace('{a}', String(g.have)).replace('{b}', String(g.need)) : g.state === 'full' ? $t(K + 'g_full', 'Enough people. Each orders on their own.') : $t(K + 'g_ended', 'Ended')}
      right={g.state === 'open' ? <Chip label={g.mine ? $t(K + 'leave', 'Leave') : $t(K + 'join', 'Join')} active={!!g.mine} onPress={() => join(g, !!g.mine)} /> : undefined} />)
      : <Text style={T.small}>{$t(K + 'g_none', 'No group buy here yet. Start one from a product.')}</Text>}<StreetDeal groups={gs} name={name} onJoin={join} /></Card> : null}
  </Section>;
}

/** 32: start a group buy from a product. */
export function GroupStart({ store, product, show }: { store: string; product: string; show: Show }) {
  const on = useSwitch('groupBuy'); const [need, setNeed] = useState('5'); const { busy, run } = useRun(show); const key = useRef(newKey());
  if (!on) return null;
  const go = () => run(async () => { await call('POST', `/shop/stores/${enc(store)}/group-buys`, { productId: product, need: Number(need), hours: 24, key: key.current }); key.current = newKey(); show($t(K + 'g_started', 'Started. Share the store with neighbours.')); });
  return <Card style={{ marginTop: S.sm }}><Text style={T.h3}>{$t(K + 'g_start', 'Buy together with neighbours')}</Text><View style={[wrap, { marginTop: S.sm, alignItems: 'center' }]}><Field label={$t(K + 'g_need', 'How many in all')} value={need} keyboardType="number-pad" maxLength={3} onChangeText={v => setNeed(v.replace(/\D/g, ''))} style={{ width: 140 }} /><Btn small title={$t(K + 'g_go', 'Start')} disabled={busy || Number(need) < 2} onPress={go} /></View></Card>;
}

/** 15 for the store: its counter chats, and a bill from its own live products. */
export function CounterInbox({ id, navigation, show }: { id: string; navigation: any; show: Show }) {
  const on = useSwitch('shopCounter'); const [products, setProducts] = useState<{ id: string; name: string }[]>([]); const [rows, setRows] = useState<{ chat: string; billed: boolean }[] | null>(null); const [bill, setBill] = useState<{ chat: string; qty: Record<string, number> } | null>(null); const [no, setNo] = useState<string | null>(null); const { busy, run } = useRun(show);
  const load = () => { if (!on) return; setNo(null); call<{ items: { chat: string; billed: boolean }[] }>('GET', `/shop/stores/${enc(id)}/bill-counters`).then(r => setRows(r.items)).catch(e => setNo(e?.message ?? $t('app.ux6.load_failed', "Couldn't load this. Try again."))); };
  useEffect(load, [id, on]);
  if (!on) return null;
  const send = () => run(async () => { const lines = Object.entries(bill!.qty).filter(([, q]) => q > 0).map(([productId, qty]) => ({ productId, qty })); await call('POST', `/shop/stores/${enc(id)}/bill-counters/${enc(bill!.chat)}/bill`, { lines }); setBill(null); show($t(K + 'bill_sent', 'Bill sent in the chat')); load(); });
  return <Section title={$t(K + 'counters', 'Counter chats')}>{no ? <LoadError msg={no} onRetry={load} style={{ marginBottom: S.sm }} /> : null}<Card>{rows === null ? null : rows.length ? rows.map((r, n) => <View key={r.chat}><Row icon="chat" title={$t(K + 'customer_n', 'Customer {n}').replace('{n}', String(rows.length - n))} sub={r.billed ? $t(K + 'billed', 'Bill sent') : $t(K + 'no_bill', 'No bill yet')} onPress={() => navigation.navigate('ChatRoom', { id: r.chat })} right={<Chip label={$t(K + 'bill', 'Bill')} onPress={() => { setBill({ chat: r.chat, qty: {} }); if (!products.length) keep.products(id, 'live', '').then(x => setProducts(x.items.map(i => ({ id: i.id, name: i.name })))).catch(() => {}); }} />} />
    {bill?.chat === r.chat ? <View style={{ paddingVertical: S.sm }}>{products.slice(0, 60).map(p => <View key={p.id} style={{ flexDirection: 'row', alignItems: 'center', gap: S.sm }}><Text style={[T.body, { flex: 1 }]}>{p.name}</Text><Chip label="−" onPress={() => setBill(b => b && { ...b, qty: { ...b.qty, [p.id]: Math.max(0, (b.qty[p.id] ?? 0) - 1) } })} /><Text style={T.body}>{bill.qty[p.id] ?? 0}</Text><Chip label="+" onPress={() => setBill(b => b && { ...b, qty: { ...b.qty, [p.id]: (b.qty[p.id] ?? 0) + 1 } })} /></View>)}
      <Btn small style={{ marginTop: S.sm, alignSelf: 'flex-start' }} title={$t(K + 'send_bill', 'Send the bill')} disabled={busy || !Object.values(bill.qty).some(q => q > 0)} onPress={send} /></View> : null}</View>)
    : <Text style={T.small}>{$t(K + 'no_counters', 'No customer has opened a chat yet.')}</Text>}</Card></Section>;
}

/** 33 + 48 on a helper's page. */
export function HelperRecord({ id }: { id: string }) {
  const on = useSwitch('homeTrust'); const [r, setR] = useState<{ done: number; stars: number | null; reviews: number; hero: boolean } | null>(null);
  useEffect(() => { if (on) call<typeof r>('GET', `/home/helpers/${enc(id)}/trust`).then(setR).catch(() => {}); }, [id, on]);
  if (!on || !r) return null;
  return <Card style={{ marginBottom: S.sm }}><Row icon={r.hero ? 'shield' : 'check'} title={r.hero ? $t(K + 'hero', 'Trusted nearby') : $t(K + 'record', 'Their record')}
    sub={[(r.done === 1 ? $t(K + 'done_one', '1 visit finished') : $t(K + 'done_n', '{n} visits finished')).replace('{n}', String(r.done)), r.stars != null ? $t(K + 'stars_n', '{s} stars from {n} people').replace('{s}', String(r.stars)).replace('{n}', String(r.reviews)) : $t(K + 'no_stars', 'No stars yet')].join(', ')} /></Card>;
}

/** 31 under a driver's own open trip that takes parcels. Taking one is the usual shop job, with its checks. */
export function TripShopJobs({ trip, show }: { trip: { id: string; parcels?: boolean; state?: string }; show: Show }) {
  const on = useSwitch('multiStop'); const [items, setItems] = useState<{ id: string; from: string; to: string; packets: number; pay: number | null }[] | null>(null); const { busy, run } = useRun(show);
  if (!on || !trip.parcels || (trip.state && trip.state !== 'open')) return null;
  const look = () => run(async () => setItems((await call<{ items: any[] }>('GET', `/lift/trips/${enc(trip.id)}/shop-jobs`)).items));
  const take = (jid: string) => run(async () => { await call('POST', `/shop-jobs/${enc(jid)}/take`); setItems(x => x && x.filter(j => j.id !== jid)); show($t(K + 'taken', 'Added to your stops')); });
  return <View style={{ marginTop: S.sm }}>{items === null ? <Btn small kind="ghost" icon="layers" title={$t(K + 'on_way', 'Shop deliveries on my way')} disabled={busy} onPress={look} />
    : items.length ? items.map(j => <Row key={j.id} icon="gift" title={arrows(`${j.from} → ${j.to}`)} sub={[j.packets > 1 ? $t(K + 'packets', '{n} packets').replace('{n}', String(j.packets)) : '', j.pay != null ? rupeeText(j.pay) : ''].filter(Boolean).join(', ') || undefined} right={<Chip label={$t(K + 'take', 'Take')} onPress={() => take(j.id)} />} />)
    : <Text style={T.small}>{$t(K + 'none_on_way', 'No shop delivery on your way now.')}</Text>}</View>;
}
