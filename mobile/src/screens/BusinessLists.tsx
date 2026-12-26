// Suppliers and places of a business (features.loopvibBusiness + bizSuppliers, bizPlaces; OFF; backend/app/biz_extra.py). Two lists for the owner and the
// admins of the business only. Nothing here orders, pays or changes the stock of the shop.
import { PhoneField } from '../components/PhoneField';
import React, { useCallback, useState } from 'react';
import { Linking, Text, View } from 'react-native';
import { useFocusEffect } from '@react-navigation/native';
import { C, S, T } from '../theme/tokens';
import { Btn, Chip, Field, Header, LoadState, Row, Screen, Tag, ToggleRow, useToast } from '../components/UI';
import { Card } from '../components/CompactCard';
import { call } from '../lib/api';
import { t as $t, useSwitch } from '../lib/config';
import { KINDS, find, newPlace, newSupplier, ready, whole, type Kind, type Place, type Supplier } from '../lib/businessLists';

const K = 'app.screens.BusinessLists.';
const wrap = { flexDirection: 'row' as const, flexWrap: 'wrap' as const, gap: S.sm }; const gap = { marginBottom: S.md };
const failed = (e: any) => e?.message ?? $t(K + 'failed', 'Not done. Try again.');
const kindWord = (k: Kind) => ({ branch: $t(K + 'branch', 'Branch'), warehouse: $t(K + 'warehouse', 'Warehouse'), franchise: $t(K + 'franchise', 'Franchise'), office: $t(K + 'office', 'Office') })[k];
const onlyYou = () => <Text style={[T.small, gap]}>{$t(K + 'only_you', 'Only the owner and admins of your business see this list.')}</Text>;
const Call = ({ phone }: { phone: string }) => phone ? <Btn small kind="ghost" title={$t(K + 'call', 'Call')} onPress={() => { Linking.openURL(`tel:${phone}`).catch(() => {}); }} /> : null;

function useList<R extends { id?: string }>(on: boolean, path: string) {
  const { toast, show } = useToast(); const [rows, setRows] = useState<R[] | null>(null); const [err, setErr] = useState<string | null>(null); const [busy, setBusy] = useState(false); const [open, setOpen] = useState<R | null>(null); const [sure, setSure] = useState(false); const [q, setQ] = useState('');
  const load = useCallback(() => { setErr(null); if (on) call<{ items: R[] }>('GET', path).then(r => { setRows(r.items); setErr(null); }).catch(e => setErr(failed(e))); }, [on, path]);
  useFocusEffect(useCallback(() => { load(); }, [load]));
  const run = async (f: () => Promise<{ items: R[] }>, said: string) => { if (busy) return; setBusy(true); try { setRows((await f()).items); setOpen(null); setSure(false); show(said); } catch (e) { show(failed(e), 'err'); } finally { setBusy(false); } };
  return { toast, rows, err, busy, load, open, q, setQ, sure, set: (p: Partial<R>) => setOpen(o => o && { ...o, ...p }), edit: (r: R | null) => { setSure(false); setOpen(r); },
    save: (r: R) => run(() => call('PUT', path, r), $t(K + 'saved', 'Saved')), remove: (id: string) => sure ? run(() => call('DELETE', `${path}/${id}`), $t(K + 'removed', 'Removed')) : setSure(true) };
}
type List<R extends { id?: string }> = ReturnType<typeof useList<R>>;
const Page = ({ title, toast, children }: { title: string; toast?: React.ReactNode; children: React.ReactNode }) => <View style={{ flex: 1 }}><Screen><Header title={title} />{children}</Screen>{toast}</View>;
const Off = ({ title }: { title: string }) => <Page title={title}><Text style={T.small}>{$t(K + 'off', "This isn't available right now.")}</Text></Page>;
/** Save, back and remove under a form; removing asks once more. */
function Foot<R extends { id?: string; name: string }>({ x, r }: { x: List<R>; r: R }) {
  return <View style={[wrap, { marginTop: S.md }]}><Btn small title={$t(K + 'save', 'Save')} disabled={x.busy || r.name.trim().length < 2} onPress={() => x.save(r)} /><Btn small kind="ghost" title={$t(K + 'back', 'Back to the list')} onPress={() => x.edit(null)} />
    {r.id ? <Btn small kind="ghost" title={x.sure ? $t(K + 'sure', 'Yes, remove it') : $t(K + 'remove', 'Remove')} disabled={x.busy} onPress={() => x.remove(r.id!)} /> : null}</View>;
}
const Search = ({ x }: { x: { q: string; setQ: (s: string) => void } }) => <Field label={$t(K + 'find', 'Find in this list')} value={x.q} onChangeText={x.setQ} maxLength={40} autoCorrect={false} />;

export function BusinessSuppliers() {
  const a = useSwitch('loopvibBusiness'); const b = useSwitch('bizSuppliers'); const on = a && b; const x = useList<Supplier>(on, '/org/suppliers'); const title = $t(K + 'suppliers', 'Suppliers'); const r = x.open;
  if (!on) return <Off title={title} />;
  if (r) return <Page title={r.id ? r.name || title : $t(K + 'new_supplier', 'New supplier')} toast={x.toast}><Card>
    <Field label={$t(K + 'name', 'Name')} value={r.name} onChangeText={name => x.set({ name })} maxLength={80} />
    <Field label={$t(K + 'brings', 'What they bring (optional)')} value={r.brings} onChangeText={brings => x.set({ brings })} maxLength={200} />
    <Field label={$t(K + 'person', 'Who you talk to (optional)')} value={r.person} onChangeText={person => x.set({ person })} maxLength={60} />
    <PhoneField label={$t(K + 'phone', 'Phone (optional)')} value={r.phone} onChange={phone => x.set({ phone })} />
    <Field label={$t(K + 'email', 'E-mail (optional)')} value={r.email} onChangeText={email => x.set({ email })} keyboardType="email-address" autoCapitalize="none" maxLength={120} />
    <Field label={$t(K + 'gstin', 'GSTIN (optional)')} value={r.gstin} onChangeText={gstin => x.set({ gstin: gstin.toUpperCase() })} autoCapitalize="characters" maxLength={15} />
    <Field label={$t(K + 'note', 'Note (optional)')} value={r.note} onChangeText={note => x.set({ note })} maxLength={300} multiline />
    <Foot x={x} r={r} /></Card></Page>;
  return <Page title={title} toast={x.toast}>{onlyYou()}
    {!x.rows ? <LoadState loading={!x.err} err={x.err ?? undefined} onRetry={x.load} /> : <><Btn small title={$t(K + 'add_supplier', 'Add a supplier')} onPress={() => x.edit(newSupplier())} style={{ ...gap, alignSelf: 'flex-start' }} />
      {x.rows.length > 5 ? <Search x={x} /> : null}
      {find(x.rows, x.q).map(s => <Card key={s.id} style={gap}><Row icon="users" title={s.name} sub={[s.brings, s.person].filter(Boolean).join(' · ')} onPress={() => x.edit(s)} /><View style={wrap}><Call phone={s.phone} /></View></Card>)}
      {!x.rows.length ? <LoadState empty={$t(K + 'none_suppliers', 'No suppliers yet.')} /> : null}</>}</Page>;
}

export function BusinessPlaces() {
  const a = useSwitch('loopvibBusiness'); const b = useSwitch('bizPlaces'); const on = a && b; const x = useList<Place>(on, '/org/places'); const title = $t(K + 'places', 'Places'); const r = x.open;
  if (!on) return <Off title={title} />;
  if (r) { const line = (i: number, p: Partial<Place['stock'][number]>) => x.set({ stock: r.stock.map((l, j) => j === i ? { ...l, ...p } : l) });
    return <Page title={r.id ? r.name || title : $t(K + 'new_place', 'New place')} toast={x.toast}><Card style={gap}>
      <View style={[wrap, gap]}>{KINDS.map(k => <Chip key={k} label={kindWord(k)} active={r.kind === k} onPress={() => x.set({ kind: k })} />)}</View>
      <Field label={$t(K + 'name', 'Name')} value={r.name} onChangeText={name => x.set({ name })} maxLength={80} />
      <ToggleRow label={$t(K + 'open', 'Open now')} value={r.open} onChange={open => x.set({ open })} />
      <Field label={$t(K + 'address', 'Address (optional)')} value={r.address} onChangeText={address => x.set({ address })} maxLength={200} multiline />
      <Field label={$t(K + 'pin', 'PIN code (optional)')} value={r.pin} onChangeText={pin => x.set({ pin })} keyboardType="number-pad" maxLength={6} />
      <Field label={$t(K + 'person_place', 'Who looks after it (optional)')} value={r.person} onChangeText={person => x.set({ person })} maxLength={60} />
      <PhoneField label={$t(K + 'phone', 'Phone (optional)')} value={r.phone} onChange={phone => x.set({ phone })} />
      <Field label={$t(K + 'note', 'Note (optional)')} value={r.note} onChangeText={note => x.set({ note })} maxLength={300} multiline /></Card>
      <Card><Text style={T.h3} accessibilityRole="header">{$t(K + 'kept', 'What is kept here (optional)')}</Text>
        <Text style={[T.small, gap]}>{$t(K + 'kept_sub', 'For your own count. It does not change the stock in your shop.')}</Text>
        {r.stock.map((l, i) => <View key={i} style={{ paddingBottom: S.sm, marginBottom: S.sm, borderBottomWidth: 1, borderBottomColor: C.line }}>
          <Field label={$t(K + 'thing', 'Thing')} value={l.name} onChangeText={name => line(i, { name })} maxLength={60} />
          <View style={{ flexDirection: 'row', alignItems: 'flex-end', gap: S.sm }}><View style={{ flex: 1 }}><Field label={$t(K + 'qty', 'How many')} value={l.qty ? String(l.qty) : ''} onChangeText={v => line(i, { qty: whole(v) })} keyboardType="number-pad" maxLength={8} /></View>
            <View style={{ flex: 1 }}><Field label={$t(K + 'unit', 'Unit')} placeholder={$t("app.screens.BusinessLists.kg", "kg")} value={l.unit} onChangeText={unit => line(i, { unit })} maxLength={12} autoCapitalize="none" /></View>
            <View style={{ flex: 1 }}><Field label={$t(K + 'low', 'Low at')} value={l.low ? String(l.low) : ''} onChangeText={v => line(i, { low: whole(v) })} keyboardType="number-pad" maxLength={8} /></View></View>
          <Btn small kind="ghost" title={$t(K + 'remove_line', 'Remove this line')} onPress={() => x.set({ stock: r.stock.filter((_, j) => j !== i) })} style={{ alignSelf: 'flex-start' }} /></View>)}
        {r.stock.length < 200 ? <Btn small kind="ghost" title={$t(K + 'add_line', 'Add a line')} onPress={() => x.set({ stock: [...r.stock, { name: '', qty: 0, unit: '', low: 0 }] })} style={{ alignSelf: 'flex-start' }} /> : null}
        <Foot x={{ ...x, save: p => x.save(ready(p)) }} r={r} /></Card></Page>; }
  return <Page title={title} toast={x.toast}>{onlyYou()}
    {!x.rows ? <LoadState loading={!x.err} err={x.err ?? undefined} onRetry={x.load} /> : <><Btn small title={$t(K + 'add_place', 'Add a place')} onPress={() => x.edit(newPlace())} style={{ ...gap, alignSelf: 'flex-start' }} />
      {x.rows.length > 5 ? <Search x={x} /> : null}
      {find(x.rows, x.q).map(p => <Card key={p.id} style={gap}><Row icon="shop" title={p.name} sub={[kindWord(p.kind), p.address, p.person].filter(Boolean).join(' · ')} onPress={() => x.edit(p)} />
        <View style={[wrap, { alignItems: 'center' }]}>{!p.open ? <Tag label={$t(K + 'closed', 'Closed')} /> : null}{p.stock.length ? <Text style={T.small}>{(p.stock.length === 1 ? $t(K + 'thing_one', '1 thing kept') : $t(K + 'things', '{n} things kept')).replace('{n}', String(p.stock.length))}</Text> : null}<Call phone={p.phone} /></View>
        {p.low?.length ? <Text style={[T.small, { marginTop: S.sm, fontWeight: '700' }]}>{$t(K + 'runs_low', 'Runs low: {x}').replace('{x}', p.low.join(', '))}</Text> : null}</Card>)}
      {!x.rows.length ? <LoadState empty={$t(K + 'none_places', 'No places yet.')} /> : null}</>}</Page>;
}
