import { withParams } from '../components/RouteGuard';
// Event plan: who is coming, food for all with votes, rides home, and who paid, on one page (server: own_plans.py; ownApps + ownEventPlan, OFF). It belongs to a plan of a chat (Plan Board).
// People write the choices and prices. Ordering and booking open the apps; no money moves here.
import React, { useState } from 'react';
import { Pressable, Text, View } from 'react-native';
import { Avatar, Btn, Card, Chip, Field, Header, LoadState, Screen, ToggleRow, useToast } from '../components/UI';
import { call, online } from '../lib/api';
import { t as $t, useSwitch } from '../lib/config';
import { inr, dateTime } from '../lib/locale';
import { Off, failed, useLoad, wrap } from '../shop/storeKit';
import { C, R, S, T } from '../theme/tokens';
import { openDoor, type Way } from './door';
import { paidPart, paise } from './dishRules';
import { useDoor } from './useDoor';

const K = 'app.own.event.'; type Who = { id: string; name: string; hue?: number } | null;
type Food = { id: string; title: string; place: string; price: number | null; by: Who; mine: boolean; votes: number };
type View_ = { id: string; title: string; place: string; startsAt: number; mine: boolean; me: string | null; coming: Who[]; waiting: number; rides: boolean; each: number | null; food: Food[]; myFood: string | null; iPaid: boolean; paid: number };
const row = { flexDirection: 'row', alignItems: 'center', gap: S.md } as const;

function EventPlanBody({ route }: any) {
  const id = String(route?.params?.id ?? ''), a = useSwitch('ownApps'), b = useSwitch('ownEventPlan'), on = a && b; const at = `/own-plans/${encodeURIComponent(id)}`; const { toast, show } = useToast();
  const l = useLoad(on && id ? () => call<View_>('GET', at) : null, [on, id]); const food = useDoor('food', on), ride = useDoor('ride', on); const [busy, setBusy] = useState(false), [add, setAdd] = useState(false), [f, setF] = useState({ title: '', place: '', price: '' }), [each, setEach] = useState<string | null>(null);
  const title = $t(K + 'title', 'Event plan'); if (!on) return <Off title={title} />; const v = l.v;
  const run = async (g: () => Promise<View_ | void>) => { if (busy) return; setBusy(true); try { const r = await g(); if (r) l.set(r); } catch (e) { show(failed(e), 'err'); } finally { setBusy(false); } };
  const me = (x: object) => run(() => call<View_>('PUT', `${at}/me`, x)); const set = (x: object) => run(() => call<View_>('PUT', at, x));
  const door = (w: Way) => { const d = w === 'food' ? food : ride; return d ? <Btn small icon="link" title={(w === 'food' ? $t(K + 'order', 'Order in {app}') : $t(K + 'book', 'Book in {app}')).replace('{app}', d.name)} disabled={busy} onPress={() => run(async () => { if (!(await openDoor(d))) show($t('app.own.no_open', 'It couldn’t be opened on this phone.'), 'err'); })} /> : null; };
  const price = paise(f.price), pay = each === null ? undefined : paise(each);
  const when = v ? dateTime(new Date(v.startsAt), { weekday: 'short', day: 'numeric', month: 'short', hour: 'numeric', minute: '2-digit' }) : '';
  return <View style={{ flex: 1 }}><Screen><Header title={v?.title ?? title} sub={v ? [when, v.place].filter(Boolean).join(', ') : undefined} /><LoadState loading={!v && !l.err} err={l.err} onRetry={l.load} offline={!online()} />
    {v ? <><Card><Text style={T.h3}>{$t(K + 'who', 'Who is coming')}</Text><View style={[wrap, { marginTop: S.md, alignItems: 'center' }]}>{v.coming.slice(0, 8).map((p, i) => p ? <Avatar key={p.id} name={p.name} hue={p.hue ?? i * 47} size={38} /> : null)}<Text style={[T.body, { fontWeight: '700' }]}>{$t(K + 'count', '{a} yes, {b} waiting').replace('{a}', String(v.coming.length)).replace('{b}', String(v.waiting))}</Text></View>
        <View style={[wrap, { marginTop: S.md }]}>{([['yes', $t(K + 'yes', 'I am coming')], ['maybe', $t(K + 'maybe', 'Maybe')], ['no', $t(K + 'no', 'I can’t')]] as const).map(([k, n]) => <Chip key={k} label={n} active={v.me === k} onPress={() => run(async () => { await call('POST', `/addons/b6/plans/${encodeURIComponent(id)}/rsvp`, { answer: k }); l.load(); })} />)}</View></Card>
      <Card style={{ marginTop: S.md }}><Text style={T.h3}>{$t(K + 'food', 'Food')}</Text><Text style={T.small}>{v.food.length ? $t(K + 'vote', 'Tap the one you like. One vote each.') : $t(K + 'no_food', 'Add a choice, then everybody votes.')}</Text>
        {v.food.map((x, i) => { const sel = v.myFood === x.id; return <View key={x.id}><Pressable accessibilityRole="radio" accessibilityState={{ checked: sel }} accessibilityLabel={`${x.title}, ${x.votes}`} disabled={busy} onPress={() => me({ food: sel ? null : x.id })}
          style={{ ...row, marginTop: S.sm, padding: S.md, borderRadius: R.lg, borderWidth: 2, borderColor: sel ? C.violet : C.line }}><View style={{ flex: 1 }}><Text style={[T.body, { fontWeight: '700' }]}>{x.title}</Text>{x.place || x.price ? <Text style={T.small}>{[x.place, x.price ? inr(x.price) : ''].filter(Boolean).join(', ')}</Text> : null}</View>
          <Text style={[T.h3, { color: i === 0 && x.votes ? C.violet : C.inkSoft }]}>{x.votes}</Text></Pressable>
          {x.mine ? <Pressable accessibilityRole="button" hitSlop={{ top: 10, bottom: 10, left: 12, right: 12 }} onPress={() => run(() => call<View_>('DELETE', `${at}/food/${x.id}`))}><Text style={[T.small, { color: C.danger, marginTop: 6, marginLeft: S.md }]}>{$t(K + 'drop', 'Take away')}</Text></Pressable> : null}</View>; })}
        {add ? <><Field label={$t(K + 'f_title', 'What to eat')} value={f.title} onChangeText={x => setF({ ...f, title: x })} maxLength={80} /><Field label={$t(K + 'f_place', 'From which place, if you know')} value={f.place} onChangeText={x => setF({ ...f, place: x })} maxLength={80} /><Field label={$t(K + 'f_price', 'About how much for all, ₹')} value={f.price} onChangeText={x => setF({ ...f, price: x })} keyboardType="decimal-pad" maxLength={9} />
          <View style={[wrap, { marginTop: S.sm }]}><Btn small title={$t(K + 'add_go', 'Add it')} disabled={busy || f.title.trim().length < 2 || price === undefined} onPress={() => run(async () => { const r = await call<View_>('POST', `${at}/food`, { title: f.title.trim(), place: f.place.trim(), price }); setAdd(false); setF({ title: '', place: '', price: '' }); return r; })} /><Btn small kind="ghost" title={$t(K + 'cancel', 'Cancel')} onPress={() => setAdd(false)} /></View></>
          : <View style={[wrap, { marginTop: S.md }]}><Btn small kind="ghost" icon="plus" title={$t(K + 'add', 'Add a choice')} onPress={() => setAdd(true)} />{door('food')}</View>}</Card>
      {v.mine || v.rides ? <Card style={{ marginTop: S.md }}>{v.mine ? <ToggleRow label={$t(K + 'rides', 'Rides home')} value={v.rides} onChange={rides => set({ rides })} /> : <Text style={T.h3}>{$t(K + 'rides', 'Rides home')}</Text>}<Text style={T.small}>{$t(K + 'rides_sub', 'Everyone books their own.')}</Text>{v.rides ? <View style={{ alignItems: 'flex-start', marginTop: S.sm }}>{door('ride')}</View> : null}</Card> : null}
      {v.each || v.mine ? <Card style={{ marginTop: S.md }}><View style={row}><Text style={[T.h3, { flex: 1 }]}>{$t(K + 'each', 'Each pays')}</Text><Text style={T.h2}>{v.each ? inr(v.each) : ''}</Text></View>
        {v.each ? <><View accessible accessibilityLabel={$t(K + 'paid_n', '{a} of {b} said they paid').replace('{a}', String(v.paid)).replace('{b}', String(v.coming.length))} style={{ height: 10, borderRadius: 5, backgroundColor: C.line, marginTop: S.sm, overflow: 'hidden' }}><View style={{ width: `${paidPart(v.paid, v.coming.length) * 100}%`, height: 10, borderRadius: 5, backgroundColor: C.violet }} /></View>
          <Text style={[T.small, { marginTop: 6 }]}>{$t(K + 'paid_n', '{a} of {b} said they paid').replace('{a}', String(v.paid)).replace('{b}', String(v.coming.length))}</Text>{v.me === 'yes' ? <ToggleRow label={$t(K + 'i_paid', 'I paid my share')} value={v.iPaid} onChange={paid => me({ paid })} /> : null}</> : null}
        {v.mine ? each === null ? <View style={{ alignItems: 'flex-start', marginTop: S.sm }}><Chip label={v.each ? $t(K + 'each_change', 'Change it') : $t(K + 'each_set', 'Set the share')} onPress={() => setEach(v.each ? String(v.each / 100) : '')} /></View>
          : <><Field label={$t(K + 'each_f', 'Share of one person, ₹')} value={each} onChangeText={setEach} keyboardType="decimal-pad" maxLength={9} /><View style={[wrap, { marginTop: S.sm }]}><Btn small title={$t(K + 'save', 'Save')} disabled={busy || pay === undefined} onPress={() => run(async () => { const r = await call<View_>('PUT', at, { each: pay ?? 0 }); setEach(null); return r; })} /><Btn small kind="ghost" title={$t(K + 'cancel', 'Cancel')} onPress={() => setEach(null)} /></View></> : null}
        <Text style={[T.small, { marginTop: S.sm }]}>{$t(K + 'no_money', 'LoopVib moves no money here. People pay each other their own way.')}</Text></Card> : null}</> : null}
  </Screen>{toast}</View>;
}
/** Opened without the id it shows (old link, stale back stack): says so with a way back, never loads for ever. */
export const EventPlan = withParams(EventPlanBody, ['id'], 'Event plan');
