// A store's special days (shopDays, OFF) and its orders to collect (shopPickupPlan, OFF). Server: shop_days.py, shop_pickup.py.
import React, { useState } from 'react';
import { Text, View } from 'react-native';
import { Btn, Card, Chip, Field, LoadState, Row, Section, Tag, ToggleRow, useToast } from '../components/UI';
import { confirm } from '../lib/dialog';
import { online } from '../lib/api';
import { t as $t, useSwitch } from '../lib/config';
import { dateTime } from '../lib/locale';
import { C, S, T } from '../theme/tokens';
import { HoursEdit } from './HoursEdit';
import { keep, type SpecialDay } from './storeApi';
import { Frame, Off, Wait, failed, useLoad, useStore, wrap } from './storeKit';
import { goodDay, goodTime, isoDay } from './storeRules';
import type { Hours } from './storeTypes';

const K = 'app.shop.store.';
type Form = { id?: string; name: string; from: string; to: string; closed: boolean; a: string; b: string; services: string[]; cut: string; most: string; offers: string; notice: string };
const NEW: Form = { name: '', from: '', to: '', closed: true, a: '', b: '', services: [], cut: '', most: '', offers: '', notice: '' };
const digits = (x: string, n: number) => x.replace(/\D/g, '').slice(0, n);
const num = (x: string) => (x ? Number(x) : null);

export function ShopStoreDays({ route }: any) {
  const id = String(route?.params?.id ?? ''), on = useSwitch('shopDays'), { store } = useStore(id), l = useLoad(id && on ? () => keep.days(id) : null, [id, on]); const { toast, show } = useToast(), [f, setF] = useState<Form | null>(null), [busy, setBusy] = useState(false);
  const title = $t(K + 'sd_title', 'Special days'); if (!on) return <Off title={title} />;
  const run = async (go: () => Promise<void>) => { if (busy) return; setBusy(true); try { await go(); } catch (e) { show(failed(e), 'err'); } finally { setBusy(false); } };
  const v = l.v, may = store ? ['owner', 'manager'].includes(store.role) : false, name = (x: string) => v?.services.find(s => s.id === x)?.name ?? x;
  const what = (d: SpecialDay) => [d.closed ? $t(K + 'closed', 'Closed') : '', d.hours.map(h => h.join(' - ')).join(', '), d.cutoffMin != null ? $t(K + 'sd_cut_n', 'Order {n} minutes before').replace('{n}', String(d.cutoffMin)) : '', d.most != null ? $t(K + 'sd_most_n', 'At most {n} at one time').replace('{n}', String(d.most)) : '', d.offers ? d.offers.length ? $t(K + 'sd_only', 'Only these offers: {c}').replace('{c}', d.offers.join(', ')) : $t(K + 'sd_no_offers', 'No offers') : '', d.services.map(name).join(', '), d.notice].filter(Boolean).join('. ');
  const span = (d: SpecialDay) => (d.from === d.to ? d.from : $t(K + 'from_to', '{a} to {b}').replace('{a}', d.from).replace('{b}', d.to));
  const save = () => run(async () => { if (!f) return; const to = f.to || f.from, a = goodTime(f.a), b = goodTime(f.b);
    if (f.name.trim().length < 2) return show($t(K + 'sd_name_bad', 'Give the day a name'), 'err'); if (!goodDay(f.from) || !goodDay(to) || to < f.from) return show($t(K + 'h_bad', 'Write the days like 2027-01-14'), 'err'); if (!f.closed && (f.a || f.b) && (!a || !b || a === b)) return show($t(K + 'sd_time_bad', 'Write both times like 09:00'), 'err');
    l.set(await keep.setDay(id, { ...(f.id ? { id: f.id } : null), name: f.name.trim(), from: f.from, to, closed: f.closed, hours: !f.closed && a && b ? [[a, b]] : [], services: f.services, cutoffMin: num(f.cut), most: num(f.most), offers: f.offers.trim() ? f.offers.trim().toLowerCase() === 'none' ? [] : f.offers.split(',').map(x => x.trim()).filter(Boolean) : null, notice: f.notice.trim() })); setF(null); show($t(K + 'saved', 'Saved')); });
  const edit = (d: SpecialDay) => setF({ id: d.id, name: d.name, from: d.from, to: d.to, closed: d.closed, a: d.hours[0]?.[0] ?? '', b: d.hours[0]?.[1] ?? '', services: d.services, cut: d.cutoffMin == null ? '' : String(d.cutoffMin), most: d.most == null ? '' : String(d.most), offers: d.offers ? d.offers.join(', ') || 'none' : '', notice: d.notice });
  const drop = (d: SpecialDay) => run(async () => { if (!(await confirm({ title: $t(K + 'sd_drop', 'Take {n} away?').replace('{n}', d.name), message: $t(K + 'sd_drop_m', 'Your usual times count again on that day.'), ok: $t(K + 'remove', 'Remove'), destructive: true }))) return; await keep.dropDay(id, d.id); l.load(); });
  return <View style={{ flex: 1 }}><Frame id={id} page="ShopStoreDays" store={store} title={title} sub={store?.name}><Wait v={v} err={l.err} load={l.load} />{v ? <>
    <Text style={[T.small, { marginBottom: S.md }]}>{$t(K + 'sd_note', 'Only these days are different. Your usual opening hours stay as they are.')}</Text>
    {!v.items.length && !f ? <LoadState empty={$t(K + 'sd_none', 'No special days yet.')} offline={!online()} /> : null}
    {v.items.length ? <Card>{v.items.map(d => <View key={d.id}><Row icon="calendar" title={`${d.name}, ${span(d)}`} sub={what(d)} />{may ? <View style={wrap}><Btn small kind="ghost" title={$t(K + 'change', 'Change')} disabled={busy} onPress={() => edit(d)} /><Btn small kind="ghost" title={$t(K + 'remove', 'Remove')} disabled={busy} onPress={() => drop(d)} /></View> : null}</View>)}</Card> : null}
    {may && !f ? <Btn style={{ marginTop: S.md }} icon="plus" title={$t(K + 'sd_add', 'Add a special day')} onPress={() => setF(NEW)} /> : null}
    {f ? <Card style={{ marginTop: S.md }}>
      {!f.id && v.names.length ? <><Text style={T.small}>{$t(K + 'sd_pick', 'Choose a holiday, or write your own day')}</Text><View style={[wrap, { marginTop: S.sm }]}>{v.names.slice(0, 12).map(x => <Chip key={x.date + x.name} label={`${x.name}, ${x.date}`} active={f.name === x.name && f.from === x.date} onPress={() => setF({ ...f, name: x.name, from: x.date, to: x.date })} />)}</View></> : null}
      <Field label={$t(K + 'sd_name', 'Name of the day')} value={f.name} onChangeText={x => setF({ ...f, name: x })} maxLength={80} />
      <View style={{ flexDirection: 'row', gap: S.md }}><View style={{ flex: 1 }}><Field label={$t(K + 'h_first', 'First day')} value={f.from} onChangeText={x => setF({ ...f, from: x })} placeholder={isoDay()} maxLength={10} /></View><View style={{ flex: 1 }}><Field label={$t(K + 'h_last', 'Last day')} value={f.to} onChangeText={x => setF({ ...f, to: x })} placeholder={isoDay()} maxLength={10} /></View></View>
      <ToggleRow label={$t(K + 'sd_closed', 'Closed all day')} value={f.closed} onChange={closed => setF({ ...f, closed })} />
      {!f.closed ? <><View style={{ flexDirection: 'row', gap: S.md }}><View style={{ flex: 1 }}><Field label={$t(K + 'h_from', 'From')} value={f.a} onChangeText={x => setF({ ...f, a: x })} maxLength={5} placeholder="09:00" /></View><View style={{ flex: 1 }}><Field label={$t(K + 'h_to', 'To')} value={f.b} onChangeText={x => setF({ ...f, b: x })} maxLength={5} placeholder="20:00" /></View></View><Text style={T.small}>{$t(K + 'sd_empty', 'Leave anything empty that stays as usual.')}</Text>
        <Field label={$t(K + 'sd_cut', 'Last order, minutes before')} value={f.cut} onChangeText={x => setF({ ...f, cut: digits(x, 5) })} keyboardType="number-pad" /><Field label={$t(K + 'sd_most', 'Most orders or bookings at one time')} value={f.most} onChangeText={x => setF({ ...f, most: digits(x, 4) })} keyboardType="number-pad" /><Field label={$t(K + 'sd_offers', 'Offer codes that count (none: no offers)')} value={f.offers} onChangeText={x => setF({ ...f, offers: x })} autoCapitalize="characters" maxLength={200} /></> : null}
      <Text style={[T.small, { marginTop: S.md }]}>{$t(K + 'sd_for', 'For what? Nothing chosen: everything')}</Text><View style={[wrap, { marginTop: S.sm }]}>{v.services.map(x => <Chip key={x.id} label={x.name} active={f.services.includes(x.id)} onPress={() => setF({ ...f, services: f.services.includes(x.id) ? f.services.filter(y => y !== x.id) : [...f.services, x.id] })} />)}</View>
      <Field label={$t(K + 'sd_notice', 'What people read (optional)')} value={f.notice} onChangeText={x => setF({ ...f, notice: x })} maxLength={200} multiline />
      <View style={[wrap, { marginTop: S.md }]}><Btn small title={$t(K + 'save', 'Save')} disabled={busy} onPress={save} /><Btn small kind="ghost" title={$t(K + 'sd_leave', 'Cancel')} onPress={() => setF(null)} /></View></Card> : null}
    {v.staff.length ? <Section title={$t(K + 'sd_staff', 'Set by LoopVib for your area')}><Card>{v.staff.map(d => <Row key={d.id} icon="flag" title={`${d.name}, ${span(d)}`} sub={what(d)} />)}</Card></Section> : null}</> : null}</Frame>{toast}</View>;
}

export function ShopStorePickups({ navigation, route }: any) {
  const id = String(route?.params?.id ?? ''), on = useSwitch('shopPickupPlan'), { store } = useStore(id), l = useLoad(id && on ? () => keep.pickups(id) : null, [id, on]); const { toast, show } = useToast(), [h, setH] = useState<Hours | null>(null), [busy, setBusy] = useState(false);
  const title = $t(K + 'pu_title', 'To be collected'); if (!on) return <Off title={title} />;
  const v = l.v, may = store ? ['owner', 'manager'].includes(store.role) : false, at = (t: number) => dateTime(new Date(t), { day: 'numeric', month: 'short', hour: 'numeric', minute: '2-digit' });
  const save = async (x: Hours | null) => { if (busy || !v) return; setBusy(true); try { const r = await keep.setPickupHours(id, x); l.set({ ...v, hours: r.hours }); setH(null); show($t(K + 'saved', 'Saved')); } catch (e) { show(failed(e), 'err'); } finally { setBusy(false); } };
  return <View style={{ flex: 1 }}><Frame id={id} page="ShopStorePickups" store={store} title={title} sub={store?.name}><Wait v={v} err={l.err} load={l.load} />{v ? <>
    {!v.items.length ? <LoadState empty={$t(K + 'pu_none', 'Nothing waits to be collected.')} offline={!online()} /> : null}
    {v.items.length ? <Card>{v.items.map(o => <Row key={o.id} icon={o.ready ? 'check' : 'clock'} title={o.number} sub={[o.lines.map(x => `${x.qty} × ${x.name}`).join(', '), o.laterAt ? at(o.laterAt) : $t(K + 'pu_soon', 'As soon as it is ready')].join('\n')} right={<Tag label={o.waiting ? $t(K + 'pu_late', 'Waits long') : o.ready ? $t(K + 'is_ready', 'Ready') : $t(K + 'pu_making', 'Not ready')} {...(o.waiting ? { color: C.danger } : {})} />} onPress={() => navigation.navigate('ShopStoreOrder', { id, part: o.id })} />)}</Card> : null}
    <Text style={[T.small, { marginTop: S.sm }]}>{$t(K + 'pu_code', 'Open the order and type the code the buyer shows.')}</Text>
    {may ? <Section title={$t(K + 'pu_hours', 'When can people collect?')}><Card>{h ? <><HoursEdit value={h} onChange={setH} /><View style={[wrap, { marginTop: S.md }]}><Btn small title={$t(K + 'save', 'Save')} disabled={busy} onPress={() => save(h)} /><Btn small kind="ghost" title={$t(K + 'sd_leave', 'Cancel')} onPress={() => setH(null)} /></View></>
      : <><Text style={T.body}>{v.hours ? $t(K + 'pu_own', 'You have own times for collecting.') : $t(K + 'pu_all', 'The whole time you are open.')}</Text><View style={[wrap, { marginTop: S.sm }]}><Btn small kind="ghost" title={v.hours ? $t(K + 'change', 'Change') : $t(K + 'pu_set', 'Set own times')} onPress={() => setH(v.hours ?? store?.hours ?? {})} />{v.hours ? <Btn small kind="ghost" title={$t(K + 'pu_drop', 'The whole time you are open')} disabled={busy} onPress={() => save(null)} /> : null}</View></>}</Card></Section> : null}</> : null}</Frame>{toast}</View>;
}
