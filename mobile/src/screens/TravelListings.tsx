// A business lists its stays, tours and parking places (server: backend/app/mobility.py; travelListings, OFF). People see one only after our team accepted it.
import { useOpenFormGuard } from '../lib/unsaved';
import React, { useCallback, useEffect, useState } from 'react';
import { ScrollView, View } from 'react-native';
import { Btn, Chip, Field, Header, LoadState, Screen, ToggleRow, useToast } from '../components/UI';
import { OffNote } from '../components/OffNote';
import { Card, Text } from './rjiKit';
import { C, S, T } from '../theme/tokens';
import { call } from '../lib/api';
import { t as $t, useSwitch } from '../lib/config';
import { pickMedia } from '../lib/media';
import { uploadMedia } from '../lib/uploads';
import { dayShort, daysFrom } from '../lib/shopBookRules';
import { bodyOf, emptyForm, formOf, KINDS, kindWord, lackOf, priceLine, unitsOf, unitWord, type Form, type Lack, type Mine } from '../lib/mobility';
import { here } from './ShopVehicles';
import { Pics } from './Stays';

const K = 'app.screens.TravelListings.';
const failed = (e: any) => e?.message ?? $t(K + 'failed', "That didn't work. Try again.");
const wrap = { flexDirection: 'row', flexWrap: 'wrap', gap: S.sm } as const;
const need = (l: Lack) => ({ name: $t(K + 'n_name', 'Give it a name.'), price: $t(K + 'n_price', 'Type the price.'), many: $t(K + 'n_many', 'How many are there? 1 to 5000.'), guests: $t(K + 'n_guests', 'How many people in one room? 1 to 50.'), days: $t(K + 'n_days', 'How many days does the tour take? 1 to 60.'), starts: $t(K + 'n_starts', 'Choose at least one day the tour starts.'), licence: $t(K + 'n_licence', 'Type your licence or registration number.'),
  cancel: $t(K + 'n_cancel', 'Hours for calling off: 0 to 720.'), offer: $t(K + 'n_offer', 'An offer needs the percent, 1 to 90, and its last day.'), area: $t(K + 'n_area', 'Type the area and city.'), place: $t(K + 'n_place', 'Stand at the place and tap "Use this place".') })[l];
const Days = ({ label, value, onChange }: { label: string; value: string[]; onChange: (d: string[]) => void }) => <View style={{ marginBottom: S.sm }}><Text style={[T.small, { marginBottom: S.xs }]}>{label}</Text><ScrollView horizontal showsHorizontalScrollIndicator={false} contentContainerStyle={{ gap: S.sm }}>
  {daysFrom(Date.now(), 120, []).map(d => <Chip key={d} label={dayShort(d)} active={value.includes(d)} onPress={() => onChange(value.includes(d) ? value.filter(x => x !== d) : [...value, d].sort())} />)}</ScrollView></View>;

export function TravelListings({ navigation }: any) {
  const on = useSwitch('travelListings'); const { toast, show } = useToast(); const title = $t(K + 'title', 'Stays, tours and parking'); const [list, setList] = useState<Mine[] | null>(null); const [err, setErr] = useState<string | null>(null); const [f, setF] = useState<Form | null>(null); const [sure, setSure] = useState<string | null>(null); const [busy, setBusy] = useState(false);
  const load = useCallback(() => { if (!on) return; setErr(null); call<{ items: Mine[] }>('GET', '/org/listings').then(r => setList(r.items)).catch(e => setErr(failed(e))); }, [on]); useEffect(load, [load]);
  useOpenFormGuard(navigation, f);   // leaving with a half-filled listing asks first
  if (!on) return <Screen><Header title={title} /><OffNote text={$t(K + 'off', "This isn't available right now.")} of={['travelListings']} /></Screen>;
  const run = async (fn: () => Promise<unknown>) => { if (busy) return; setBusy(true); try { await fn(); } catch (e) { show(failed(e), 'err'); } finally { setBusy(false); } };
  const set = (x: Partial<Form>) => setF(y => y && { ...y, ...x }); const num = (v: string) => v.replace(/\D/g, ''); const lack = f ? lackOf(f) : null;
  const picture = () => run(async () => { const m = await pickMedia('gallery', 'images'); if (m) { const url = (await uploadMedia(m.uri, m.mime, m.name)).url; setF(y => y && { ...y, pictures: [...y.pictures, url].slice(0, 8) }); } });
  const place = () => run(async () => { const p = await here(show); if (p) setF(y => y && { ...y, lat: p.lat, lng: p.lng, area: y.area || p.name }); });
  const save = () => run(async () => { if (!f || lack) return; const b = bodyOf(f); await (f.id ? call('PATCH', `/org/listings/${f.id}`, { listing: b, seen: f.seen }) : call('POST', '/org/listings', b)); setF(null); load(); show($t(K + 'saved', 'Saved. New words and pictures show after our team checked them.')); });
  const hide = (v: Mine) => run(async () => { await call('PATCH', `/org/listings/${v.id}`, { listing: bodyOf({ ...formOf(v), paused: !v.paused }), seen: v.at }); load(); });
  const drop = (v: Mine) => run(async () => { if (sure !== v.id) { setSure(v.id); return; } setSure(null); await call('DELETE', `/org/listings/${v.id}`); load(); });
  return <View style={{ flex: 1 }}><Screen onRefresh={f ? undefined : load}><Header title={title} sub={$t(K + 'sub', 'People ask, you say yes, and they pay you.')} onBack={f ? () => setF(null) : undefined} />
    {!list ? <LoadState loading={!err} err={err ?? undefined} onRetry={load} /> : null}
    {f ? <Card><Text style={[T.h3, { marginBottom: S.sm }]}>{kindWord(f.kind, $t)}</Text>
      <Field label={$t(K + 'name', 'Name')} value={f.name} maxLength={80} onChangeText={name => set({ name })} /><Field label={$t(K + 'about', 'What people should know')} value={f.about} maxLength={1000} multiline onChangeText={about => set({ about })} />
      {unitsOf(f.kind).length > 1 ? <View style={[wrap, { marginBottom: S.sm }]}>{unitsOf(f.kind).map(u => <Chip key={u} label={$t(K + 'per', 'Price for {u}').replace('{u}', unitWord(u, $t))} active={f.unit === u} onPress={() => set({ unit: u })} />)}</View> : null}
      <Field label={`${$t(K + 'price', 'Price in rupees for')} ${unitWord(f.unit, $t)}`} value={f.price} maxLength={9} keyboardType="decimal-pad" onChangeText={price => set({ price })} />
      <Field label={f.kind === 'stay' ? $t(K + 'rooms', 'Rooms of this kind') : f.kind === 'tour' ? $t(K + 'seats', 'People on one tour') : $t(K + 'spaces', 'Parking spaces')} value={f.many} maxLength={4} keyboardType="number-pad" onChangeText={v => set({ many: num(v) })} />
      {f.kind === 'stay' ? <Field label={$t(K + 'guests', 'People in one room')} value={f.guests} maxLength={2} keyboardType="number-pad" onChangeText={v => set({ guests: num(v) })} /> : null}
      {f.kind === 'tour' ? <><Field label={$t(K + 'days', 'How many days it takes')} value={f.days} maxLength={2} keyboardType="number-pad" onChangeText={v => set({ days: num(v) })} /><Days label={$t(K + 'starts', 'Days it starts')} value={f.starts} onChange={starts => set({ starts })} /></> : <Days label={$t(K + 'closed', 'Days you are closed')} value={f.closed} onChange={closed => set({ closed })} />}
      <Field label={$t(K + 'includes', 'What is included, one on each line')} value={f.includes} maxLength={1000} multiline onChangeText={includes => set({ includes })} />
      <Field label={$t(K + 'offer', 'Offer: percent less (optional)')} value={f.offer} maxLength={2} keyboardType="number-pad" onChangeText={v => set({ offer: num(v), ...(num(v) ? {} : { offerUntil: null }) })} />
      {f.offer ? <View style={{ marginBottom: S.sm }}><Text style={[T.small, { marginBottom: S.xs }]}>{$t(K + 'offer_until', 'Last day of the offer')}</Text><ScrollView horizontal showsHorizontalScrollIndicator={false} contentContainerStyle={{ gap: S.sm }}>{daysFrom(Date.now(), 90, []).map(d => <Chip key={d} label={dayShort(d)} active={f.offerUntil === d} onPress={() => set({ offerUntil: d })} />)}</ScrollView></View> : null}
      <Field label={$t(K + 'cancel', 'Call off at least this many hours before')} value={f.cancelHours} maxLength={3} keyboardType="number-pad" onChangeText={v => set({ cancelHours: num(v) })} />
      <Field label={$t(K + 'terms', 'Your conditions (people say yes to them)')} value={f.terms} maxLength={1500} multiline onChangeText={terms => set({ terms })} />
      <Field label={$t(K + 'licence', 'Licence or registration number (only our team sees it)')} value={f.licence} maxLength={60} autoCapitalize="characters" onChangeText={licence => set({ licence })} />
      <Field label={$t(K + 'area', 'Area and city')} value={f.area} maxLength={120} onChangeText={area => set({ area })} />
      <View style={[wrap, { marginVertical: S.sm }]}><Btn small kind="ghost" icon="pin" disabled={busy} title={f.lat === null ? $t(K + 'use_place', 'Use this place') : $t(K + 'place_again', 'Place is set. Set again')} onPress={place} /><Btn small kind="ghost" icon="image" disabled={busy || f.pictures.length >= 8} title={$t(K + 'picture', 'Add a picture')} onPress={picture} />
        {f.pictures.length ? <Btn small kind="ghost" icon="trash" disabled={busy} title={$t(K + 'drop_picture', 'Remove the last picture')} onPress={() => set({ pictures: f.pictures.slice(0, -1) })} /> : null}</View><Pics urls={f.pictures} />
      {lack ? <Text style={[T.small, { marginBottom: S.sm }]} accessibilityLiveRegion="polite">{need(lack)}</Text> : null}
      <View style={wrap}><Btn small title={busy ? '…' : $t(K + 'save', 'Save')} disabled={busy || !!lack} onPress={save} /><Btn small kind="ghost" title={$t(K + 'back', 'Cancel')} onPress={() => setF(null)} /></View></Card>
      : list ? <><View style={[wrap, { marginBottom: S.md }]}>{KINDS.map(k => <Btn key={k} small icon="plus" title={kindWord(k, $t)} onPress={() => setF(emptyForm(k, list[0]))} />)}</View>
        <Btn small kind="ghost" title={$t(K + 'requests', 'Requests of customers')} style={{ alignSelf: 'flex-start', marginBottom: S.md }} onPress={() => navigation.navigate('TravelRequests', { side: 'shop' })} /></> : null}
    {list && !list.length && !f ? <Text style={[T.small, { color: C.inkSoft }]}>{$t(K + 'empty', 'Nothing here yet. Add a room, a tour or a parking place.')}</Text> : null}
    {f ? null : list?.map(v => <Card key={v.id}><Pics urls={v.pictures.slice(0, 1)} /><Text style={T.h3}>{v.name}</Text><Text style={T.small}>{[kindWord(v.kind, $t), priceLine(v, $t), v.area].join(', ')}</Text>
      <Text style={[T.small, { marginTop: S.xs, color: v.state === 'refused' ? C.danger : C.ink }]}>{v.state === 'new' ? $t(K + 's_new', 'Our team is checking it') : v.state === 'refused' ? `${$t(K + 's_refused', 'Not accepted')}: ${v.reason}` : v.paused ? $t(K + 's_paused', 'Hidden by you') : $t(K + 's_ok', 'People can see it')}</Text>
      <View style={[wrap, { marginTop: S.sm }]}><Btn small kind="ghost" title={$t(K + 'change', 'Change')} disabled={busy} onPress={() => setF(formOf(v))} /><Btn small kind="ghost" title={v.paused ? $t(K + 'show', 'Show again') : $t(K + 'hide', 'Hide for now')} disabled={busy} onPress={() => hide(v)} />
        <Btn small kind={sure === v.id ? 'danger' : 'ghost'} icon="trash" title={sure === v.id ? $t(K + 'drop_sure', 'Tap again to remove') : $t(K + 'remove', 'Remove')} disabled={busy} onPress={() => drop(v)} /></View></Card>)}
  </Screen>{toast}</View>;
}
