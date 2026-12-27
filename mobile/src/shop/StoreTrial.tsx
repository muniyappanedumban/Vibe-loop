// Who LoopVib may call about a store (shopContact, OFF) and test stores (storeTrial, OFF). Server: shop_checks.py, shop_trial.py.
// A test order is no order: no money, no stock, no delivery. Every line of this page says so.
import React, { useEffect, useState } from 'react';
import { Pressable, Text, View } from 'react-native';
import { Btn, Card, Chip, Field, Header, LoadState, Row, Screen, Section, Tag, useToast } from '../components/UI';
import { EmptyNote } from '../components/ListStates';
import { online } from '../lib/api';
import { t as $t, useSwitch } from '../lib/config';
import { dateTime } from '../lib/locale';
import { C, S, T } from '../theme/tokens';
import { inr } from '../lib/locale';
import { PhoneField, digitsOf } from '../components/PhoneField';
import { keep, type StoreContact, type Trial, type TrialOrder, type TrialStep } from './storeApi';
import { Off, Pic, Wait, failed, useLoad, wrap } from './storeKit';
import { contactLacks, newKey } from './storeRules';

const K = 'app.shop.store.';
const ROLE_OF = (r: StoreContact['role']): string => ({ owner: $t(K + 'r_owner', 'Owner'), partner: $t(K + 'ct_partner', 'Partner'), manager: $t(K + 'r_manager', 'Manager'), other: $t(K + 'ct_other', 'Somebody else') })[r];
const LACK = (x: string): string => ({ name: $t(K + 'ct_n_name', 'Write the name of the person'), phone: $t(K + 'ct_n_phone', 'Write the 10 numbers of the phone'), email: $t(K + 'ct_n_email', 'This e-mail address is not complete') } as Record<string, string>)[x] ?? x;
export const NO_CONTACT: StoreContact = { name: '', role: 'owner', phone: '', email: '' };

/** The fields only; the page around them saves. */
export function ContactFields({ v, put, tried }: { v: StoreContact; put: (x: StoreContact) => void; tried: boolean }) {
  const no = tried ? contactLacks(v) : [], bad = (x: string) => (no.includes(x) ? <Text accessibilityRole="alert" style={[T.small, { color: C.danger, marginTop: 4 }]}>{LACK(x)}</Text> : null);
  return <><Text style={T.h3}>{$t(K + 'ct_title', 'Who may we call about the store?')}</Text><Text style={T.small}>{$t(K + 'ct_note', 'Only LoopVib sees this. Buyers never do.')}</Text>
    <Field label={$t(K + 'ct_name', 'Name')} value={v.name} onChangeText={name => put({ ...v, name })} maxLength={80} />{bad('name')}
    <View style={[wrap, { marginTop: S.sm }]}>{(['owner', 'partner', 'manager', 'other'] as const).map(r => <Chip key={r} label={ROLE_OF(r)} active={v.role === r} onPress={() => put({ ...v, role: r })} />)}</View>
    <PhoneField label={$t(K + 'ct_phone', 'Phone')} value={v.phone} onChange={x => put({ ...v, phone: digitsOf(x).slice(0, 10) })} />{bad('phone')}
    <Field label={$t(K + 'ct_email', 'E-mail (optional)')} value={v.email} onChangeText={x => put({ ...v, email: x.trim() })} keyboardType="email-address" autoCapitalize="none" maxLength={120} />{bad('email')}</>;
}

/** The same fields as a card of Store details, with its own button. */
export function ContactCard({ id }: { id: string }) {
  const on = useSwitch('shopContact'), l = useLoad(on && id ? () => keep.contact(id) : null, [on, id]); const [v, put] = useState<StoreContact>(NO_CONTACT), [tried, setTried] = useState(false), [busy, setBusy] = useState(false); const { toast, show } = useToast();
  useEffect(() => { if (l.v?.contact) put(l.v.contact); }, [l.v]); if (!on) return null;
  const save = async () => { if (busy) return; if (contactLacks(v).length) return setTried(true); setBusy(true); try { l.set(await keep.setContact(id, v)); setTried(false); show($t(K + 'saved', 'Saved')); } catch (e) { show(failed(e), 'err'); } finally { setBusy(false); } };
  return <Card style={{ marginTop: S.md }}><Wait v={l.v} err={l.err} load={l.load} />{l.v ? <><ContactFields v={v} put={put} tried={tried} /><Btn small style={{ marginTop: S.md, alignSelf: 'flex-start' }} title={$t(K + 'save', 'Save')} disabled={busy} onPress={save} /></> : null}{toast}</Card>;
}

const WORD = (s: TrialOrder['state']): string => ({ placed: $t(K + 'tr_placed', 'New'), accepted: $t(K + 'tr_accepted', 'Accepted'), refused: $t(K + 'tr_refused', 'Refused'), packed: $t(K + 'tr_packed', 'Packed'), picked_up: $t(K + 'tr_picked_up', 'On the way'), delivered: $t(K + 'tr_delivered', 'Done'), cancelled: $t(K + 'tr_cancelled', 'Cancelled') })[s];
const DO = (s: TrialStep): string => ({ accept: $t(K + 'tr_d_accept', 'Yes, accept'), refuse: $t(K + 'tr_d_refuse', 'No'), packed: $t(K + 'tr_d_packed', 'It is packed'), picked_up: $t(K + 'tr_d_picked', 'It left the store'), delivered: $t(K + 'tr_d_done', 'It was handed over'), cancel: $t(K + 'tr_d_cancel', 'Cancel') })[s];
const when = (t: number) => dateTime(new Date(t), { day: 'numeric', month: 'short', hour: 'numeric', minute: '2-digit' });

/** Test stores this person may use: shown above My stores, and only when there is one. */
export function TrialRows({ navigation, only, page }: { navigation: any; only?: string; /** the only thing on its page: says that it loads and that there is none */ page?: boolean }) {
  const on = useSwitch('storeTrial'), l = useLoad(on ? () => keep.trials() : null, [on]); const items = (l.v?.items ?? []).filter(x => !only || x.id === only); if (on && page && !items.length) return l.v && !l.err ? <EmptyNote icon="shop" text={$t(K + 'tr_no_store', 'You have no test store right now.')} /> : <Wait v={l.v} err={l.err} load={l.load} />; if (!on || !items.length) return null;
  return <Card style={{ marginBottom: S.md }}>{items.map(x => <Row key={x.id} icon="shop" title={$t(K + 'tr_door', 'Test {name}').replace('{name}', x.name)} sub={$t(K + 'tr_until', 'Test orders only, no money. Until {d}').replace('{d}', when(x.until))} onPress={() => navigation.navigate('ShopTrial', { id: x.id })} />)}</Card>;
}

export function ShopTrial({ navigation, route }: any) {
  const id = String(route?.params?.id ?? ''), on = useSwitch('storeTrial'), l = useLoad(on && id ? () => keep.trial(id) : null, [on, id]); const { toast, show } = useToast(); const [n, setN] = useState<Record<string, number>>({}), [way, setWay] = useState(''), [note, setNote] = useState(''), [key, setKey] = useState(newKey), [busy, setBusy] = useState(false);
  useEffect(() => { if (!on || !id) return; const t = setInterval(l.load, 30_000); return () => clearInterval(t); }, [l.load, on, id]);
  const title = $t(K + 'tr_title', 'Test store'); if (!on) return <Off title={title} />;
  if (!id) return <Screen><Header title={title} /><TrialRows navigation={navigation} page /></Screen>;
  const v: Trial | null = l.v, by = way || v?.ways[0]?.id || '';
  const lines = Object.entries(n).filter(([, q]) => q > 0).map(([x, qty]) => { const [productId, variantId] = x.split('|'); return { productId, variantId: variantId || null, qty }; });
  const priceOf = (p: string, z: string | null) => { const x = v?.products.find(i => i.id === p); return (z ? x?.sizes.find(s => s.id === z)?.price : x?.price) ?? 0; }, sum = lines.reduce((a, x) => a + priceOf(x.productId, x.variantId) * x.qty, 0);
  const run = async (f: () => Promise<void>) => { if (busy) return; setBusy(true); try { await f(); } catch (e) { show(failed(e), 'err'); } finally { setBusy(false); } };
  const order = () => run(async () => { await keep.trialOrder(id, { key, way: by, lines, note: note.trim() }); setKey(newKey()); setN({}); setNote(''); show($t(K + 'tr_sent', 'Test order sent')); l.load(); });
  const step = (o: TrialOrder, s: TrialStep) => run(async () => { await keep.trialStep(id, o.id, s); l.load(); });
  const knob = (x: string, name: string, d: -1 | 1) => <Pressable accessibilityRole="button" accessibilityLabel={(d < 0 ? $t(K + 'tr_less', 'One less: {name}') : $t(K + 'tr_more', 'One more: {name}')).replace('{name}', name)} disabled={d < 0 && !n[x]} onPress={() => setN(m => ({ ...m, [x]: Math.max(0, Math.min(99, (m[x] ?? 0) + d)) }))} style={{ width: 44, height: 44, alignItems: 'center', justifyContent: 'center' }}><Text style={[T.h2, { color: d < 0 && !n[x] ? C.inkSoft : C.violet }]}>{d < 0 ? '−' : '+'}</Text></Pressable>;
  const line = (x: string, name: string, price: number | null, picture?: string | null) => <View key={x} style={{ flexDirection: 'row', alignItems: 'center', gap: S.md, minHeight: 60 }}><Pic uri={picture} size={44} /><View style={{ flex: 1 }}><Text style={T.body}>{name}</Text><Text style={T.small}>{price == null ? $t(K + 'tr_no_price', 'No price yet') : inr(price)}</Text></View>
    {price == null ? null : <>{knob(x, name, -1)}<Text accessibilityLabel={`${name}: ${n[x] ?? 0}`} style={[T.body, { minWidth: 24, textAlign: 'center' }]}>{n[x] ?? 0}</Text>{knob(x, name, 1)}</>}</View>;
  return <View style={{ flex: 1 }}><Screen><Header title={v?.name ?? title} sub={v ? $t(K + 'tr_until', 'Test orders only, no money. Until {d}').replace('{d}', when(v.until)) : undefined} /><Wait v={v} err={l.err} load={l.load} />
    {v ? <><Card><Text style={T.body}>{$t(K + 'tr_note', 'This store is not open yet. Nothing you order here is sold, paid or delivered. It only shows how an order goes.')}</Text></Card>
      <Section title={$t(K + 'tr_make', 'Make a test order')}>{!v.products.length ? <LoadState empty={$t(K + 'tr_empty', 'The store has no products yet.')} offline={!online()} /> : <Card>{v.products.flatMap(p => (p.sizes.length ? p.sizes.map(z => line(`${p.id}|${z.id}`, `${p.name}, ${z.name}`, z.price, p.picture)) : [line(p.id, p.name, p.price, p.picture)]))}
        <View accessibilityRole="radiogroup" style={[wrap, { marginTop: S.md }]}>{v.ways.map(w => <Chip key={w.id} label={w.name} active={by === w.id} onPress={() => setWay(w.id)} />)}</View><Field label={$t(K + 'tr_words', 'A note (optional)')} value={note} onChangeText={setNote} maxLength={200} />
        <Btn style={{ marginTop: S.md }} title={lines.length ? $t(K + 'tr_order', 'Send test order, {sum}').replace('{sum}', inr(sum)) : $t(K + 'tr_pick', 'Choose a product')} disabled={busy || !lines.length || !by} onPress={order} /></Card>}</Section>
      <Section title={$t(K + 'tr_orders', 'Test orders')}>{!v.orders.length ? <LoadState empty={$t(K + 'tr_none', 'No test orders yet.')} offline={!online()} /> : null}{v.orders.map(o => <Card key={o.id} style={{ marginBottom: S.sm }}><View style={{ flexDirection: 'row', gap: S.md, alignItems: 'center' }}><View style={{ flex: 1 }}><Text style={[T.body, { fontWeight: '700' }]}>{o.number}</Text><Text style={T.small}>{[o.who, when(o.at)].filter(Boolean).join(', ')}</Text></View><Tag label={WORD(o.state)} /></View>
        <Text style={[T.body, { marginTop: S.sm }]}>{o.lines.map(x => `${x.qty} × ${x.name}${x.size ? `, ${x.size}` : ''}`).join('\n')}</Text><Text style={T.small}>{[inr(o.total), o.note].filter(Boolean).join('. ')}</Text>
        {o.next.length ? <View style={[wrap, { marginTop: S.sm }]}>{o.next.map(s => <Btn key={s} small kind={s === 'refuse' || s === 'cancel' ? 'ghost' : undefined} title={DO(s)} disabled={busy} onPress={() => step(o, s)} />)}</View> : null}</Card>)}</Section></> : null}
  </Screen>{toast}</View>;
}
