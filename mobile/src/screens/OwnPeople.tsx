// Around our own apps (own_people.py; ownTogether, ownFamily, ownLost, ownNotes, all OFF, all under ownApps). These pages write things down for people; the order, the ride and the money stay in the app itself.
import { vfs, vsp } from '../theme/tokens';
import * as Clipboard from 'expo-clipboard';
import React, { useState } from 'react';
import { Image, Text, View } from 'react-native';
import { C, S, T } from '../theme/tokens';
import { Avatar, Btn, Card, Chip, Field, Header, LoadState, Row, Screen, Tag, useToast } from '../components/UI';
import { call } from '../lib/api';
import { t as $t, useSwitch } from '../lib/config';
import { confirm } from '../lib/dialog';
import { clockTime, dateTime, inr } from '../lib/locale';
import { pickMedia } from '../lib/media';
import { uploadMedia } from '../lib/uploads';
import type { OneTapOrder } from '../lib/onetapRules';
import { openOwnApp } from '../lib/ownApps';
import { chat, useChat } from '../chat/useChat';
import { PartEnd } from '../chat/PartEnd';
import { useShown } from '../chat/vault';
import { withVault } from '../components/VaultGate';
import { eats, foodLine, lostText, nextTimes, NONE, paise, spice, togetherText, withItem, without, type Family, type GroupItem, type Me, type Notes, type Together, type Who } from '../lib/ownPeople';
import { mediaUri } from '../lib/mediaUri';
import { bold, failed, gap, head, useLoad, wrap } from './shop/bits';
import { ownApi, type OwnApp } from './OwnApp';
import { useShop } from '../shop/api';

const e = encodeURIComponent;
/** The page's frame: its switch, one thing at a time, a word when something failed. */
function usePage(part: string, other = '') {
  const a = useSwitch('ownApps'), b = useSwitch(part), c = useSwitch(other || part) && !!other; const { toast, show } = useToast(); const [busy, setBusy] = useState(false); const on = (a && b) || c;
  const run = async (fn: () => Promise<unknown>) => { if (busy) return; setBusy(true); try { await fn(); } catch (x) { show(failed(x), 'err'); } finally { setBusy(false); } };
  const page = (title: string, sub: string | undefined, body: React.ReactNode, load?: () => Promise<void>) => <View style={{ flex: 1 }}><Screen onRefresh={load}><Header title={title} sub={sub} />{on ? body : <LoadState empty={$t('app.shop.part_off', 'This part is turned off.')} />}</Screen>{toast}</View>;
  const copy = async (text: string) => { await Clipboard.setStringAsync(text); show($t('app.own.p.copied', 'Copied. Paste it in the app.')); };
  return { on, run, busy, show, page, copy };
}
/** Our apps of this person that are open here, as the server lists them. */
const useApps = (on: boolean) => useLoad(() => (on ? ownApi.list().then(r => r.items.filter(a => a.here && a.on)) : Promise.resolve([] as OwnApp[])), [on]).d ?? [];
const take = (a: OwnApp, copy: (t: string) => Promise<void>, text: string) => async () => { if (text) await copy(text); await openOwnApp(a); };

// ---------------------------------------------------------------- order together
/** The list of a LoopVib store (shopGroupCart, OFF): real products with today's price; the starter takes all of it into the cart. */
function StoreList({ o, cid, p, send, navigation }: { o: Together; cid: string; p: ReturnType<typeof usePage>; send: (m: string, path: string, body?: object) => Promise<void>; navigation: any }) {
  const me = o.rows.find(r => r.mine), store = o.store!;
  const put = (x: GroupItem, n: number) => { const items = withItem(me?.items ?? [], x, n).map(({ productId, variantId, qty, picks }) => ({ productId, variantId, qty, picks })); return items.length ? send('PUT', '/mine', { items }) : send('DELETE', '/mine'); };
  const choose = () => { useShop.setState({ group: { chat: cid, store: store.id } }); navigation.navigate('ShopStorePage', { id: store.id }); };
  const cart = () => p.run(async () => { await call('POST', `/own-together/${e(cid)}/cart`); useShop.setState({ group: null }); navigation.navigate('ShopCart'); });
  return <>
    <Card><View style={{ flexDirection: 'row', alignItems: 'center', justifyContent: 'space-between', gap: S.sm }}><Text style={[bold(), { flex: 1 }]}>{$t('app.own.p.orders', '{n} orders for everyone').replace('{n}', o.by.name)}</Text><Tag label={o.done ? $t('app.own.p.done', 'Ordered') : !o.open ? $t('app.own.p.closed', 'Closed') : o.ends ? $t('app.own.p.till', 'Until {t}').replace('{t}', clockTime(o.ends)) : $t('app.own.p.open', 'Open')} /></View>
      {!o.rows.length ? <Text style={[T.small, gap]}>{$t('app.own.p.nobody', 'Nobody added anything yet')}</Text> : null}
      {o.rows.map(r => <View key={r.id} style={{ marginTop: S.md }}><View style={{ flexDirection: 'row', alignItems: 'center', gap: S.md }}><Avatar name={r.name} size={36} /><Text style={[bold(), { flex: 1 }]}>{r.name}</Text>{r.amount !== null ? <Text style={bold()}>{inr(r.amount)}</Text> : null}</View>
        {(r.items ?? []).map((x, i) => <View key={i} style={{ flexDirection: 'row', alignItems: 'center', flexWrap: 'wrap', gap: S.sm, marginTop: S.xs, minHeight: r.mine && o.open ? 48 : undefined }}><Text style={[T.body, { flex: 1, minWidth: 120 }]}>{x.qty} × {x.name}</Text>
          {r.mine && o.open ? <><Chip label="−" says={`${$t('app.shop.one_less', 'One less')}, ${x.name}`} onPress={p.busy ? undefined : () => put(x, x.qty - 1)} /><Chip label="+" says={`${$t('app.shop.one_more', 'One more')}, ${x.name}`} onPress={p.busy || x.qty >= 99 ? undefined : () => put(x, x.qty + 1)} /></> : null}</View>)}</View>)}
      {o.typed !== null ? <View style={{ flexDirection: 'row', justifyContent: 'space-between', marginTop: S.md }}><Text style={[T.body, { flex: 1 }]}>{$t('app.own.p.together_sum', 'Together')}</Text><Text style={[bold(), { fontSize: vfs(18) }]}>{inr(o.typed)}</Text></View> : null}
      <Text style={[T.small, gap]}>{$t('app.own.p.store_price', 'Prices of when it was added. The cart shows the price of now, with delivery.')}</Text></Card>
    {o.open ? <Btn style={gap} icon="plus" title={$t('app.own.p.choose', 'Choose from the store')} disabled={p.busy} onPress={choose} /> : null}
    {o.mine && !o.done ? <Card style={gap}><Text style={bold()}>{$t('app.own.p.you_order', 'You order')}</Text><Text style={T.small}>{$t('app.own.p.you_pay_sub', 'The list closes and lies in your cart. You choose how it comes and pay for all.')}</Text>
      <View style={[wrap, gap]}><Btn small title={$t('app.own.p.into_cart', 'Take it into my cart')} disabled={p.busy || !o.rows.some(r => r.items?.length)} onPress={cart} /><Btn small kind="ghost" title={o.open ? $t('app.own.p.close', 'Close the list') : $t('app.own.p.reopen', 'Open it again')} disabled={p.busy} onPress={() => send('PATCH', '', { open: !o.open })} /><Btn small kind="ghost" title={$t('app.own.p.end', 'Take the list away')} disabled={p.busy} onPress={() => send('DELETE', '')} /></View></Card> : null}
    <Card style={{ ...gap, paddingVertical: vsp(4) }}><Row icon="cash" title={$t('app.own.p.who_pays', 'Who pays what')} sub={$t('app.own.p.who_pays_sub', 'Share the cost in Hush Tab')} onPress={() => navigation.navigate('HushTab', { convId: cid })} /></Card>
  </>;
}
function OwnTogetherScreen({ route, navigation }: any) {
  const p = usePage('ownTogether', 'shopGroupCart'); const own = useSwitch('ownApps'), ownList = useSwitch('ownTogether'), shopList = useSwitch('shopGroupCart'); const sid = shopList && route?.params?.storeId ? String(route.params.storeId) : null; const cid = route?.params?.convId ? String(route.params.convId) : null; const url = `/own-together/${e(cid ?? '')}`; const apps = useApps(own && ownList).filter(a => a.id !== RIDE);
  const { d, load, put, state } = useLoad(() => (p.on && cid ? call<{ order: Together | null }>('GET', url) : Promise.resolve({ order: null })), [p.on, cid]);
  const convs = useChat(s => s.convs), shown = useShown(); const chats = convs.filter(c => shown(c.id) && !c.request && !(c as any).self);      // a private chat is never listed here
  React.useEffect(() => { if (p.on && !cid) chat.refreshConvs().catch(() => {}); }, [p.on, cid]);
  const [app, setApp] = useState<string | null>(null), [place, setPlace] = useState(''), [fee, setFee] = useState(''), [ends, setEnds] = useState<number | null>(null), [mine, setMine] = useState<string | null>(null), [amount, setAmount] = useState('');
  const title = $t('app.own.p.together', 'Order together'); const o = d?.order ?? null; const mineNow = o?.rows.find(r => r.mine); const choice = app ?? apps[0]?.id ?? null; const theApp = apps.find(a => a.id === o?.app);
  const send = (m: string, path: string, body?: object) => p.run(async () => { put(await call<{ order: Together | null }>(m, url + path, body)); });
  if (!cid) return p.page(title, $t('app.own.p.which_chat', 'In which chat?'), !chats.length ? <PartEnd part="convs" none={<LoadState empty={$t('app.own.p.no_chats', 'No chats yet.')} />} /> : <Card style={{ paddingVertical: vsp(4) }}>{[...chats].sort((a, b) => Number(!!b.group) - Number(!!a.group)).slice(0, 60).map(c => <Row key={c.id} icon={c.group ? 'users' : 'user'} title={c.title} onPress={() => navigation.push('OwnTogether', { convId: c.id, ...(sid ? { storeId: sid, storeName: route.params.storeName } : null) })} />)}</Card>);
  if (!d) return p.page(title, undefined, state, load);
  if (sid && (!o || (o.done && o.store?.id !== sid))) return p.page(title, String(route.params.storeName ?? ''), <Card>
      <Text style={T.small}>{$t('app.own.p.until', 'Add food until')}</Text><View style={[wrap, { marginTop: S.sm }]}><Chip label={$t('app.own.p.no_time', 'I close it myself')} active={ends === null} onPress={() => setEnds(null)} />{nextTimes(Date.now()).map(x => <Chip key={x} label={clockTime(x)} active={ends === x} onPress={() => setEnds(x)} />)}</View>
      <Btn style={gap} title={$t('app.own.p.start', 'Start the list')} disabled={p.busy} onPress={() => send('POST', '', { app: 'loopvib', storeId: sid, ends })} />
      <Text style={[T.small, gap]}>{$t('app.own.p.store_note', 'Everyone in this chat chooses from the store. You take the list into your cart and pay for all of it.')}</Text></Card>, load);
  if (!o) return p.page(title, $t('app.own.p.together_sub', 'Everyone adds their own, one person orders'), <Card>
    {shopList ? <Btn kind="ghost" icon="shop" style={{ marginBottom: S.md }} title={$t('app.own.p.pick_store', 'Choose a store on LoopVib')} onPress={() => navigation.navigate('ShopHome')} /> : null}{!apps.length ? shopList ? <Text style={T.small}>{$t('app.own.p.pick_store_sub', 'On the page of the store, press “Order together”.')}</Text> : <Text style={T.body}>{$t('app.own.p.no_app', 'No app is open in your area yet.')}</Text> : <>
      {apps.length > 1 ? <View style={[wrap, { marginBottom: S.md }]}>{apps.map(a => <Chip key={a.id} label={a.name} active={choice === a.id} onPress={() => setApp(a.id)} />)}</View> : <Text style={[bold(), { marginBottom: S.md }]}>{apps[0].name}</Text>}
      <Field label={$t('app.own.p.place', 'From which restaurant or shop?')} value={place} onChangeText={setPlace} maxLength={80} />
      <Field label={$t('app.own.p.fee', 'Delivery cost ₹, if you know it')} value={fee} onChangeText={setFee} keyboardType="decimal-pad" maxLength={9} />
      <Text style={T.small}>{$t('app.own.p.until', 'Add food until')}</Text><View style={[wrap, { marginTop: S.sm }]}><Chip label={$t('app.own.p.no_time', 'I close it myself')} active={ends === null} onPress={() => setEnds(null)} />{nextTimes(Date.now()).map(x => <Chip key={x} label={clockTime(x)} active={ends === x} onPress={() => setEnds(x)} />)}</View>
      <Btn style={gap} title={$t('app.own.p.start', 'Start the list')} disabled={p.busy || !choice || (!!fee.trim() && paise(fee) === null)} onPress={() => send('POST', '', { app: choice, place: place.trim(), ends, fee: fee.trim() ? paise(fee) : null })} /></>}</Card>, load);
  if (o.store) return p.page(title, o.store.name, <StoreList o={o} cid={cid} p={p} send={send} navigation={navigation} />, load);
  const text = mine ?? mineNow?.text ?? ''; const list = togetherText(o, $t, inr);
  return p.page(title, [theApp?.name, o.place].filter(Boolean).join(', ') || undefined, <>
    <Card><View style={{ flexDirection: 'row', alignItems: 'center', justifyContent: 'space-between', gap: S.sm }}><Text style={[bold(), { flex: 1 }]}>{$t('app.own.p.orders', '{n} orders for everyone').replace('{n}', o.by.name)}</Text><Tag label={!o.open ? $t('app.own.p.closed', 'Closed') : o.ends ? $t('app.own.p.till', 'Until {t}').replace('{t}', clockTime(o.ends)) : $t('app.own.p.open', 'Open')} /></View>
      {!o.rows.length ? <Text style={[T.small, gap]}>{$t('app.own.p.nobody', 'Nobody added anything yet')}</Text> : null}
      {o.rows.map(r => <View key={r.id} style={{ flexDirection: 'row', alignItems: 'center', gap: S.md, marginTop: S.md }}><Avatar name={r.name} size={36} /><View style={{ flex: 1, minWidth: 0 }}><Text style={bold()}>{r.name}</Text><Text style={T.small}>{r.text}</Text></View>{r.amount !== null ? <Text style={bold()}>{inr(r.amount)}</Text> : null}</View>)}
      {o.fee !== null ? <View style={{ flexDirection: 'row', justifyContent: 'space-between', marginTop: S.md }}><Text style={[T.body, { flex: 1 }]}>{o.share !== null && o.rows.length > 1 ? $t('app.own.p.split', 'Delivery, about {s} each').replace('{s}', inr(o.share)) : $t('app.own.p.delivery', 'Delivery')}</Text><Text style={bold()}>{inr(o.fee)}</Text></View> : null}
      {o.typed !== null ? <View style={{ flexDirection: 'row', justifyContent: 'space-between', marginTop: S.sm }}><Text style={[T.body, { flex: 1 }]}>{$t('app.own.p.together_sum', 'Together')}</Text><Text style={[bold(), { fontSize: vfs(18) }]}>{inr(o.typed + (o.fee ?? 0))}</Text></View> : null}
      <Text style={[T.small, gap]}>{o.typed !== null && o.missing ? $t('app.own.p.typed_missing', 'Amounts as people typed them. {n} without an amount.').replace('{n}', String(o.missing)) : $t('app.own.p.typed', 'Amounts are what people typed. The app shows the real price.')}</Text></Card>
    {o.open ? <Card style={gap}><Field label={$t('app.own.p.mine', 'What do you want?')} value={text} onChangeText={setMine} maxLength={200} /><Field label={$t('app.own.p.amount', 'Amount ₹, if you know it')} value={amount || (mine === null && mineNow?.amount != null ? String(mineNow.amount / 100) : '')} onChangeText={x => { setAmount(x); if (mine === null) setMine(text); }} keyboardType="decimal-pad" maxLength={9} />
      <View style={wrap}><Btn small title={mineNow ? $t('app.own.p.change', 'Change mine') : $t('app.own.p.add', 'Add mine')} disabled={p.busy || !text.trim() || (!!amount.trim() && paise(amount) === null)} onPress={() => p.run(async () => { put(await call('PUT', `${url}/mine`, { text: text.trim(), amount: amount.trim() ? paise(amount) : mine === null ? mineNow?.amount ?? null : null })); setMine(null); setAmount(''); })} />{mineNow ? <Btn small kind="ghost" title={$t('app.own.p.take_off', 'Take mine off')} disabled={p.busy} onPress={() => { setMine(null); setAmount(''); send('DELETE', '/mine'); }} /> : null}</View></Card> : null}
    {o.mine ? <Card style={gap}><Text style={bold()}>{$t('app.own.p.you_order', 'You order')}</Text><Text style={T.small}>{$t('app.own.p.you_order_sub', 'The list is copied, then {a} opens. You order and pay there.').replace('{a}', theApp?.name ?? '')}</Text>
      <View style={[wrap, gap]}>{theApp ? <Btn small title={$t('app.own.p.copy_open', 'Copy and open')} disabled={p.busy || !o.rows.length} onPress={() => p.run(take(theApp, p.copy, list))} /> : <Btn small title={$t('app.own.p.copy', 'Copy the list')} disabled={!o.rows.length} onPress={() => p.run(() => p.copy(list))} />}<Btn small kind="ghost" title={o.open ? $t('app.own.p.close', 'Close the list') : $t('app.own.p.reopen', 'Open it again')} disabled={p.busy} onPress={() => send('PATCH', '', { open: !o.open })} /><Btn small kind="ghost" title={$t('app.own.p.end', 'Take the list away')} disabled={p.busy} onPress={() => p.run(async () => { if (await confirm({ title: $t('app.own.p.end_q', 'Take the list away for everyone?'), ok: $t('app.own.p.end', 'Take the list away'), destructive: true })) put(await call('DELETE', url)); })} /></View></Card> : null}
    <Card style={{ ...gap, paddingVertical: vsp(4) }}><Row icon="cash" title={$t('app.own.p.who_pays', 'Who pays what')} sub={$t('app.own.p.who_pays_sub', 'Share the cost in Hush Tab')} onPress={() => navigation.navigate('HushTab', { convId: cid })} /></Card>
  </>, load);
}
export const OwnTogether = withVault('OwnTogether', OwnTogetherScreen);

// ---------------------------------------------------------------- my notes
export function OwnNotes() {
  const p = usePage('ownNotes'); const { d, load, state } = useLoad(() => (p.on ? call<Me>('GET', '/own-people/me') : Promise.resolve(null)), [p.on]); const [n, setN] = useState<Notes | null>(null);
  const v = n ?? d?.notes ?? NONE; const food = (x: Partial<Notes['food']>) => setN({ ...v, food: { ...v.food, ...x } });
  const save = () => p.run(async () => { await call('PUT', '/own-people/me', { notes: v }); await load(); setN(null); p.show($t('app.own.p.saved', 'Saved')); });
  const photo = () => p.run(async () => { const m = await pickMedia('gallery', 'images'); if (m) { const u = await uploadMedia(m.uri, m.mime, m.name); setN({ ...v, gate: { ...v.gate, photo: u.url } }); } });
  return p.page($t('app.own.p.notes', 'My food and my door'), $t('app.own.p.notes_sub', 'Only people you say yes to see this'), !d ? state : <>
    <Card><Text style={bold()}>{$t('app.own.p.i_eat', 'I eat')}</Text><View style={[wrap, gap]}>{eats($t).map(([k, l]) => <Chip key={k} label={l} active={v.food.eats === k} onPress={() => food({ eats: v.food.eats === k ? '' : k })} />)}</View>
      <View style={[wrap, gap]}>{without($t).map(([k, l]) => <Chip key={k} label={l} active={v.food.no.includes(k)} onPress={() => food({ no: v.food.no.includes(k) ? v.food.no.filter(x => x !== k) : [...v.food.no, k] })} />)}</View>
      <View style={[wrap, gap]}>{spice($t).map(([k, l]) => <Chip key={k} label={l} active={v.food.spice === k} onPress={() => food({ spice: v.food.spice === k ? '' : k })} />)}</View>
      <View style={gap}><Field label={$t('app.own.p.food_more', 'Anything else about food')} value={v.food.text} onChangeText={text => food({ text })} maxLength={200} /></View>{foodLine(v.food, $t) ? <Btn small kind="ghost" title={$t('app.own.p.copy_food', 'Copy for an order')} onPress={() => p.run(() => p.copy(foodLine(v.food, $t)))} /> : null}</Card>
    <Card style={gap}><Field label={$t('app.own.p.ride', 'For a ride I need')} placeholder={$t('app.own.p.ride_ph', 'A car, not a bike')} value={v.ride} onChangeText={ride => setN({ ...v, ride })} maxLength={200} /></Card>
    <Card style={gap}><Field label={$t('app.own.p.gate', 'The way to my door')} placeholder={$t('app.own.p.gate_ph', 'Blue gate, second floor')} value={v.gate.text} onChangeText={text => setN({ ...v, gate: { ...v.gate, text } })} multiline maxLength={300} />
      {v.gate.photo ? <Image source={{ uri: mediaUri(v.gate.photo) ?? v.gate.photo }} style={{ width: '100%', height: 170, borderRadius: 16, marginBottom: S.md }} accessibilityLabel={$t('app.own.p.gate_photo', 'Photo of my door')} /> : null}
      <View style={wrap}><Btn small kind="ghost" title={v.gate.photo ? $t('app.own.p.other_photo', 'Another photo') : $t('app.own.p.add_photo', 'Add a photo')} disabled={p.busy} onPress={photo} />{v.gate.photo ? <Btn small kind="ghost" title={$t('app.own.p.no_photo', 'Take the photo off')} onPress={() => setN({ ...v, gate: { ...v.gate, photo: null } })} /> : null}{v.gate.text ? <Btn small kind="ghost" title={$t('app.own.p.copy_gate', 'Copy for the driver')} onPress={() => p.run(() => p.copy(v.gate.text))} /> : null}</View></Card>
    <Btn style={gap} title={$t('app.own.p.save', 'Save')} disabled={p.busy || !n} onPress={save} /></>, load);
}

// ---------------------------------------------------------------- for my family
const FOOD = 'dendo', RIDE = 'nxaride';
export function OwnFamily({ navigation }: any) {
  const p = usePage('ownFamily'); const notes = useSwitch('ownNotes'); const { d, load, put, state } = useLoad(() => (p.on ? call<Family>('GET', '/own-family') : Promise.resolve(null)), [p.on]); const apps = useApps(p.on); const [add, setAdd] = useState(''); const [at, setAt] = useState<string | null>(null);
  const food = apps.find(a => a.id === FOOD), ride = apps.find(a => a.id === RIDE);
  const off = (w: Who, q: string) => p.run(async () => { if (await confirm({ title: q.replace('{n}', w.name), ok: $t('app.own.p.take_away', 'Take away'), destructive: true })) { await call('DELETE', `/own-family/${e(w.id)}`); await load(); } });
  const send = (w: Who, a: OwnApp, kind: 'food' | 'ride') => p.run(async () => { setAt(`${w.id}:${kind}`); await take(a, p.copy, [kind === 'food' ? foodLine(w.notes?.food, $t) : w.notes?.ride ?? '', w.notes?.gate.text ?? ''].filter(Boolean).join('\n'))(); });
  const tell = (w: Who, kind: 'food' | 'ride') => p.run(async () => { await call('POST', `/own-family/${e(w.id)}/told`, { kind }); setAt(null); p.show($t('app.own.p.told', '{n} knows').replace('{n}', w.name)); });
  return p.page($t('app.own.p.family', 'For my family'), $t('app.own.p.family_sub', 'You order, they receive'), !d ? state : <>
    {d.asks.filter(x => x.state === 'asked').map(w => <Card key={w.id} style={{ marginBottom: S.md }}><Text style={bold()}>{$t('app.own.p.asks', '{n} wants to order for you').replace('{n}', w.name)}</Text><Text style={T.small}>{$t('app.own.p.asks_sub', 'After your yes they see your food choices and the way to your door. You can stop it any time.')}</Text><View style={[wrap, gap]}><Btn small title={$t('app.own.p.yes', 'Yes')} disabled={p.busy} onPress={() => p.run(async () => { await call('POST', `/own-family/${e(w.id)}/answer`, { yes: true }); await load(); })} /><Btn small kind="ghost" title={$t('app.own.p.no', 'No')} disabled={p.busy} onPress={() => p.run(async () => { await call('POST', `/own-family/${e(w.id)}/answer`, { yes: false }); await load(); })} /></View></Card>)}
    {d.people.map(w => <Card key={w.id} style={{ marginBottom: S.md }}><View style={{ flexDirection: 'row', alignItems: 'center', gap: S.md }}><Avatar name={w.name} size={42} /><View style={{ flex: 1, minWidth: 0 }}><Text style={bold()}>{w.name}</Text><Text style={T.small}>{w.state === 'asked' ? $t('app.own.p.waits', 'Hasn’t said yes yet') : [foodLine(w.notes?.food, $t), w.notes?.ride].filter(Boolean).join('. ') || $t('app.own.p.wrote_none', 'Wrote nothing down yet')}</Text></View><Chip label={$t('app.own.p.take_away', 'Take away')} onPress={() => off(w, $t('app.own.p.take_away_q', 'Take {n} off your list?'))} /></View>
      {w.state === 'yes' ? <>{w.notes?.gate.text ? <Text style={[T.body, gap]}>{w.notes.gate.text}</Text> : null}{w.notes?.gate.photo ? <Image source={{ uri: mediaUri(w.notes.gate.photo) ?? w.notes.gate.photo }} style={{ width: '100%', height: 150, borderRadius: 16, marginTop: S.sm }} accessibilityLabel={$t('app.own.p.gate_photo_of', 'Photo of the door of {n}').replace('{n}', w.name)} /> : null}
        <View style={[wrap, gap]}>{food ? <Btn small title={$t('app.own.p.send_food', 'Send food')} disabled={p.busy} onPress={() => send(w, food, 'food')} /> : null}{ride ? <Btn small kind={food ? 'ghost' : undefined} title={$t('app.own.p.send_ride', 'Send a ride')} disabled={p.busy} onPress={() => send(w, ride, 'ride')} /> : null}</View>
        {at === `${w.id}:food` || at === `${w.id}:ride` ? <Row title={$t('app.own.p.did_you', 'Did you order it?')} sub={$t('app.own.p.did_you_sub', 'Tell {n} that it comes').replace('{n}', w.name)} right={<Chip label={$t('app.own.p.tell', 'Tell')} onPress={() => tell(w, at.endsWith('food') ? 'food' : 'ride')} />} /> : null}</> : null}</Card>)}
    {d.people.length < d.most ? <Card><Field label={$t('app.own.p.add_who', 'Add a friend by name')} placeholder="@name" value={add} onChangeText={setAdd} autoCapitalize="none" autoCorrect={false} maxLength={40} /><Btn small title={$t('app.own.p.ask', 'Ask them')} disabled={p.busy || add.trim().length < 2} onPress={() => p.run(async () => { put(await call<Family>('PUT', '/own-family/asks', { handle: add.trim() })); setAdd(''); })} /><Text style={[T.small, gap]}>{$t('app.own.p.first_yes', 'They say yes first. Each of you can stop it any time.')}</Text></Card> : null}
    {d.asks.some(x => x.state === 'yes') ? <><Text style={head()}>{$t('app.own.p.for_me', 'Who may order for me')}</Text><Card style={{ paddingVertical: vsp(4) }}>{d.asks.filter(x => x.state === 'yes').map(w => <Row key={w.id} title={w.name} right={<Chip label={$t('app.own.p.stop', 'Stop')} onPress={() => off(w, $t('app.own.p.stop_q', 'Stop {n} from seeing your notes?'))} />} />)}</Card></> : null}
    {notes ? <Card style={{ ...gap, paddingVertical: vsp(4) }}><Row icon="text" title={$t('app.own.p.notes', 'My food and my door')} sub={$t('app.own.p.notes_sub', 'Only people you say yes to see this')} onPress={() => navigation.navigate('OwnNotes')} /></Card> : null}</>, load);
}

// ---------------------------------------------------------------- I forgot something
export function OwnLost() {
  const p = usePage('ownLost'); const orders = useSwitch('oneTapOrders'); const apps = useApps(p.on); const ride = apps.find(a => a.id === RIDE);
  const { d } = useLoad(() => (p.on && orders ? call<{ items: OneTapOrder[] }>('GET', '/onetap/orders').then(r => r.items.filter(o => o.app === 'ride' && o.state !== 'link').slice(0, 5)) : Promise.resolve([] as OneTapOrder[])), [p.on, orders]);
  const [which, setWhich] = useState<OneTapOrder | null>(null), [what, setWhat] = useState(0), [text, setText] = useState(''), [when, setWhen] = useState('');
  const kinds = [$t('app.own.p.phone', 'Phone'), $t('app.own.p.bag', 'Bag'), $t('app.own.p.keys', 'Keys'), $t('app.own.p.papers', 'Papers'), $t('app.own.p.other', 'Other')];
  const msg = lostText({ what: what === 4 ? '' : kinds[what], text, when: which ? dateTime(which.at) : when.trim(), ref: which?.ref ?? null }, $t); const ready = what !== 4 || !!text.trim();
  return p.page($t('app.own.p.lost', 'I forgot something'), $t('app.own.p.lost_sub', 'In a ride'), <>
    {d?.length ? <Card style={{ marginBottom: S.md, paddingVertical: vsp(4) }}>{d.map(o => <Row key={o.id} icon={which?.id === o.id ? 'check' : 'clock'} title={dateTime(o.at)} sub={o.ref ?? undefined} onPress={() => setWhich(x => (x?.id === o.id ? null : o))} />)}</Card> : null}
    <Card><Text style={bold()}>{$t('app.own.p.what', 'What is it?')}</Text><View style={[wrap, gap]}>{kinds.map((k, i) => <Chip key={k} label={k} active={what === i} onPress={() => setWhat(i)} />)}</View><View style={gap}><Field label={$t('app.own.p.looks', 'How does it look?')} placeholder={$t('app.own.p.looks_ph', 'Blue bag, a laptop inside')} value={text} onChangeText={setText} maxLength={200} />{which ? null : <Field label={$t('app.own.p.when', 'When and from where was the ride?')} value={when} onChangeText={setWhen} maxLength={120} />}</View></Card>
    <Card style={gap}><Text style={T.small}>{$t('app.own.p.your_msg', 'Your message')}</Text><Text selectable style={[T.body, { marginTop: S.sm }]}>{msg}</Text>
      {ride ? <Btn style={gap} title={$t('app.own.p.copy_open_a', 'Copy and open {a}').replace('{a}', ride.name)} disabled={p.busy || !ready} onPress={() => p.run(take(ride, p.copy, msg))} /> : <Btn style={gap} title={$t('app.own.p.copy_msg', 'Copy the message')} disabled={!ready} onPress={() => p.run(() => p.copy(msg))} />}
      <Text style={[T.small, gap]}>{$t('app.own.p.lost_note', 'Send it in the app’s help or to your driver there. LoopVib doesn’t send it for you.')}</Text></Card></>);
}
