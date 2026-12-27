// Rental shops add their own vehicles, and people find them (server shop_vehicles.py; switch shopVehicles, OFF, under the Business master).
// A vehicle shows only after staff checked the shop's licence. No booking and no payment here: people write to the shop and pay there.
import React, { useCallback, useEffect, useState } from 'react';
import { Image, View } from 'react-native';
import { useNavigation } from '@react-navigation/native';
import { Screen, Header, Btn, Chip, Field, LoadState, ToggleRow, useToast } from '../components/UI';
import { OffNote } from '../components/OffNote';
import { Card, Text } from './rjiKit';
import { C, R, S, T } from '../theme/tokens';
import { call } from '../lib/api';
import { t as $t, useConfig } from '../lib/config';
import { pickMedia } from '../lib/media';
import { askPlace } from '../lib/placePerm';
import { placeNow } from '../lib/placeNow';
import { uploadMedia } from '../lib/uploads';
import { mediaUri } from '../lib/mediaUri';
import { bodyOf, FUELS, fuelWord, kindLine, missing, nextForm, rentalsUrl, rentLine, formOf, WHEELS, wheelWord, type Form, type ForRent, type Mine, paperLack, papersFor, paperWord, type Paper } from '../lib/shopVehicles';

const K = 'app.screens.ShopVehicles.';
const useOn = () => useConfig(x => (x.cfg.features as any).loopvibBusiness === true && (x.cfg.features as any).shopVehicles === true);
const failed = (e: any) => e?.message ?? $t(K + 'failed', "That didn't work. Try again.");
const Off = ({ title, of }: { title: string; of?: string[] }) => <Screen><Header title={title} /><OffNote text={$t(K + 'off', "This isn't available right now.")} of={of} /></Screen>;
const wrap = { flexDirection: 'row', flexWrap: 'wrap', gap: S.sm } as const;
const Pic = ({ uri }: { uri: string }) => <Image source={{ uri: mediaUri(uri) ?? uri }} style={{ width: '100%', height: 170, borderRadius: R.md, marginBottom: S.sm }} accessible={false} />;

/** Where the phone is, or null with the reason shown. Asked only after a tap. */
export async function here(show: (m: string, k?: 'err') => void) {
  const L = require('expo-location');
  if (!(await askPlace(L)).granted) { show($t(K + 'no_perm', 'Location is off for LoopVib. Switch it on in your phone settings.'), 'err'); return null; }
  const p = await placeNow(L); if (!p) show($t(K + 'no_fix', "Couldn't find your place. Try again near a window or outside."), 'err');
  return p;
}

/** The shop's own list. */
export function ShopVehicles() {
  const on = useOn(); const { toast, show } = useToast(); const [list, setList] = useState<Mine[] | null>(null); const [asked, setAsked] = useState<Paper[]>([]); const [rec, setRec] = useState(false); const [err, setErr] = useState<string | null>(null); const [f, setF] = useState<Form | null>(null); const [sure, setSure] = useState<string | null>(null); const [busy, setBusy] = useState(false);
  const load = useCallback(() => { if (!on) return; setErr(null); call<{ items: Mine[]; record?: { on: boolean; papers: Paper[] } }>('GET', '/org/vehicles').then(r => { setList(r.items); setRec(!!r.record?.on); setAsked(r.record?.papers ?? []); }).catch(e => setErr(failed(e))); }, [on]);
  useEffect(load, [load]);
  const title = $t(K + 'title', 'Vehicles for rent'); if (!on) return <Off title={title} of={['loopvibBusiness', 'shopVehicles']} />;
  const run = async (fn: () => Promise<unknown>) => { if (busy) return; setBusy(true); try { await fn(); } catch (e) { show(failed(e), 'err'); } finally { setBusy(false); } };
  const lack = f ? missing(f) ?? (rec && paperLack(f, asked, Date.now()) ? 'paper' : null) : null; const setPaper = (k: Paper, x: { number?: string; until?: string }) => setF(y => y && { ...y, papers: { ...y.papers, [k]: { number: '', until: '', ...y.papers[k], ...x } } }); const set = (x: Partial<Form>) => setF(y => y && { ...y, ...x });
  const NEED: Record<string, string> = { name: $t(K + 'need_name', 'Give the vehicle a name.'), seats: $t(K + 'need_seats', 'How many can sit? 1 to 20.'), day: $t(K + 'need_day', 'Type the rent for one day.'), hour: $t(K + 'need_hour', 'The rent for an hour is not an amount.'),
    deposit: $t(K + 'need_deposit', 'The deposit is not an amount.'), licence: $t(K + 'need_licence', 'Type your rental licence number.'), area: $t(K + 'need_area', 'Type the area and city.'), place: $t(K + 'need_place', 'Stand at your shop and tap "Use this place".'), paper: $t(K + 'need_paper', 'Type the number and last day of every paper. Papers that ended are not accepted.') };
  const picture = () => run(async () => { const m = await pickMedia('gallery', 'images'); if (m) { const url = (await uploadMedia(m.uri, m.mime, m.name)).url; set({ picture: url }); } });
  const place = () => run(async () => { const p = await here(show); if (p) setF(y => y && { ...y, lat: p.lat, lng: p.lng, area: y.area || p.name }); });
  const save = () => run(async () => { if (!f || lack) return; await (f.id ? call('PATCH', `/org/vehicles/${f.id}`, bodyOf(f)) : call('POST', '/org/vehicles', bodyOf(f))); setF(null); load(); show($t(K + 'sent', 'Saved. People see it after our team checks it.')); });
  const drop = (v: Mine) => run(async () => { if (sure !== v.id) { setSure(v.id); return; } setSure(null); await call('DELETE', `/org/vehicles/${v.id}`); load(); });
  return <View style={{ flex: 1 }}><Screen>
    <Header title={title} sub={$t(K + 'sub', 'People write to you and pay at your shop.')} />
    {!list ? <LoadState loading={!err} err={err} onRetry={load} /> : null}
    {f ? <Card>
      <Field label={$t(K + 'name', 'Vehicle, for example Honda Activa 6G')} value={f.name} maxLength={60} onChangeText={name => set({ name })} />
      <View style={[wrap, { marginVertical: S.sm }]}>{WHEELS.map(w => <Chip key={w} label={wheelWord(w, $t)} active={f.wheels === w} onPress={() => set({ wheels: w })} />)}</View>
      <View style={[wrap, { marginBottom: S.sm }]}>{FUELS.map(x => <Chip key={x} label={fuelWord(x, $t)} active={f.fuel === x} onPress={() => set({ fuel: x })} />)}</View>
      <Field label={$t(K + 'seats', 'Seats')} value={f.seats} maxLength={2} keyboardType="number-pad" onChangeText={v => set({ seats: v.replace(/\D/g, '') })} />
      <Field label={$t(K + 'day', 'Rent for one day (₹)')} value={f.day} maxLength={9} keyboardType="decimal-pad" onChangeText={day => set({ day })} />
      <Field label={$t(K + 'hour', 'Rent for one hour (₹, optional)')} value={f.hour} maxLength={9} keyboardType="decimal-pad" onChangeText={hour => set({ hour })} />
      <Field label={$t(K + 'deposit', 'Deposit you give back (₹, optional)')} value={f.deposit} maxLength={9} keyboardType="decimal-pad" onChangeText={deposit => set({ deposit })} />
      <ToggleRow label={$t(K + 'helmets', 'Helmet given')} value={f.helmets} onChange={helmets => set({ helmets })} />
      <ToggleRow label={$t(K + 'driver', 'Comes with a driver')} value={f.driver} onChange={driver => set({ driver })} />
      <Field label={$t(K + 'licence', 'Rental licence number (only our team sees it)')} value={f.licence} maxLength={40} autoCapitalize="characters" onChangeText={licence => set({ licence })} />
      {rec ? <>{papersFor(asked, f.fuel).map(k => <View key={k}><Field label={`${paperWord(k, $t)}: ${$t(K + 'paper_number', 'number')}`} value={f.papers[k]?.number ?? ''} maxLength={40} autoCapitalize="characters" onChangeText={number => setPaper(k, { number })} />
        <Field label={`${paperWord(k, $t)}: ${$t(K + 'paper_until', 'valid until (day-month-year)')}`} value={f.papers[k]?.until ?? ''} maxLength={10} placeholder="31-12-2027" keyboardType="numbers-and-punctuation" onChangeText={until => setPaper(k, { until })} /></View>)}
        <Field label={$t(K + 'terms', 'Your conditions (people say yes to them)')} value={f.terms} maxLength={1500} multiline onChangeText={terms => set({ terms })} /></> : null}
      <Field label={$t(K + 'area', 'Area and city')} value={f.area} maxLength={120} onChangeText={area => set({ area })} />
      <View style={[wrap, { alignItems: 'center', marginVertical: S.sm }]}><Btn small kind="ghost" icon="pin" disabled={busy} title={f.lat === null ? $t(K + 'use_place', 'Use this place') : $t(K + 'place_again', 'Place is set. Set again')} onPress={place} />
        <Btn small kind="ghost" icon="image" disabled={busy} title={f.picture ? $t(K + 'change_picture', 'Change picture') : $t(K + 'add_picture', 'Add a picture')} onPress={picture} /></View>
      <Text style={[T.small, { color: C.inkSoft, marginBottom: S.sm }]}>{$t(K + 'place_note', 'Stand at your shop when you set the place: people see it on the map.')}</Text>
      {f.picture ? <Pic uri={f.picture} /> : null}
      {lack ? <Text style={[T.small, { marginBottom: S.sm }]} accessibilityLiveRegion="polite">{NEED[lack]}</Text> : null}
      <View style={wrap}><Btn small title={busy ? '…' : $t(K + 'save', 'Save')} disabled={busy || !!lack} onPress={save} /><Btn small kind="ghost" title={$t(K + 'cancel', 'Cancel')} onPress={() => setF(null)} /></View>
    </Card> : list ? <Btn icon="plus" title={$t(K + 'add', 'Add a vehicle')} onPress={() => setF(nextForm(list))} style={{ marginBottom: S.md }} /> : null}
    {list && !list.length && !f ? <Text style={[T.small, { color: C.inkSoft }]}>{$t(K + 'empty', 'Nothing here yet. Add the first vehicle people can rent from you.')}</Text> : null}
    {list?.map(v => <Card key={v.id}>{v.picture ? <Pic uri={v.picture} /> : null}
      <Text style={T.h3}>{v.name}</Text><Text style={T.small}>{rentLine(v, $t)}</Text><Text style={[T.small, { color: C.inkSoft }]}>{kindLine(v, $t)}</Text>
      <Text style={[T.small, { marginTop: S.xs, color: v.state === 'refused' ? C.danger : C.ink }]}>{v.state === 'new' ? $t(K + 's_new', 'Our team is checking it') : v.state === 'refused' ? `${$t(K + 's_refused', 'Not accepted')}: ${v.reason}` : v.paused ? $t(K + 's_paused', 'Hidden by you') : $t(K + 's_ok', 'People can see it')}</Text>
      {v.lacking?.length ? <Text style={[T.small, { color: C.danger }]}>{$t(K + 'lacking', 'Not shown to people: renew {list}.').replace('{list}', v.lacking.map(k => paperWord(k, $t)).join(', '))}</Text> : null}
      <View style={[wrap, { marginTop: S.sm }]}><Btn small kind="ghost" title={$t(K + 'change', 'Change')} disabled={busy} onPress={() => setF(formOf(v))} />
        {v.state === 'ok' ? <Btn small kind="ghost" title={v.paused ? $t(K + 'show', 'Show again') : $t(K + 'hide', 'Hide for now')} disabled={busy} onPress={() => run(async () => { await call('PATCH', `/org/vehicles/${v.id}`, { paused: !v.paused }); load(); })} /> : null}
        <Btn small kind={sure === v.id ? 'danger' : 'ghost'} icon="trash" title={sure === v.id ? $t(K + 'drop_sure', 'Tap again to remove') : $t(K + 'remove', 'Remove')} disabled={busy} onPress={() => drop(v)} /></View></Card>)}
  </Screen>{toast}</View>;
}

/** What people see: accepted vehicles near a point of the map, or near them after a tap. */
export function RentVehicles({ route }: any) {
  const on = useOn(); const navigation = useNavigation<any>(); const { toast, show } = useToast(); const p = route?.params ?? {};
  const [at, setAt] = useState<{ lat: number; lng: number } | null>(Number.isFinite(p.lat) && Number.isFinite(p.lng) ? { lat: p.lat, lng: p.lng } : null);
  const [flt, setFlt] = useState<{ wheels?: number; fuel?: string }>({}); const [d, setD] = useState<{ items: ForRent[]; note: string; canAsk?: boolean } | null>(null); const [err, setErr] = useState<string | null>(null); const [busy, setBusy] = useState(false);
  const url = on && at ? rentalsUrl(at, flt) : null; const [again, setAgain] = useState(0);
  useEffect(() => { if (!url) return; let live = true; setErr(null); setD(null); call<{ items: ForRent[]; note: string; canAsk?: boolean }>('GET', url).then(r => { if (live) setD(r); }).catch(e => { if (live) setErr(failed(e)); }); return () => { live = false; }; }, [url, again]);
  const title = $t(K + 'rent_title', 'Rent a vehicle'); if (!on) return <Off title={title} of={['loopvibBusiness', 'shopVehicles']} />;
  const find = async () => { if (busy) return; setBusy(true); try { const x = await here(show); if (x) setAt(x); } catch (e) { show(failed(e), 'err'); } finally { setBusy(false); } };
  const write = async (v: ForRent) => { if (busy) return; setBusy(true); try { const r = await call<{ convId: string }>('POST', `/companies/${v.shop.id}/message`); navigation.navigate('ChatRoom', { id: r.convId }); } catch (e) { show(failed(e), 'err'); } finally { setBusy(false); } };
  return <View style={{ flex: 1 }}><Screen>
    <Header title={title} sub={$t(K + 'rent_sub', 'From shops our team checked. You pay at the shop.')} />
    {!at ? <Card><Text style={[T.small, { marginBottom: S.sm }]}>{$t(K + 'rent_where', 'Show vehicles near you? Your place is used for this search only and is not saved.')}</Text><Btn small icon="pin" title={busy ? '…' : $t(K + 'near', 'Near me')} disabled={busy} onPress={find} /></Card> : <>
      <View style={[wrap, { marginBottom: S.md }]}>{WHEELS.map(w => <Chip key={w} label={wheelWord(w, $t)} active={flt.wheels === w} onPress={() => setFlt({ ...flt, wheels: flt.wheels === w ? undefined : w })} />)}
        {FUELS.map(x => <Chip key={x} label={fuelWord(x, $t)} active={flt.fuel === x} onPress={() => setFlt({ ...flt, fuel: flt.fuel === x ? undefined : x })} />)}</View>
      {!d ? <LoadState loading={!err} err={err} onRetry={() => setAgain(n => n + 1)} /> : !d.items.length ? <Text style={[T.small, { color: C.inkSoft }]}>{$t(K + 'rent_none', 'No shop has listed a vehicle within 50 km yet.')}</Text> : null}
      {d?.items.map(v => <Card key={v.id}>{v.picture ? <Pic uri={v.picture} /> : null}
        <Text style={T.h3}>{v.name}</Text><Text style={[T.small, { fontWeight: '700' }]}>{rentLine(v, $t)}</Text><Text style={[T.small, { color: C.inkSoft }]}>{kindLine(v, $t)}</Text>
        <Text style={[T.small, { marginTop: S.xs }]}>{`${v.shop.name} · ${v.area} · ${v.km} km`}</Text>
        {v.shop.message || d.canAsk ? <View style={[wrap, { marginTop: S.sm }]}>{d.canAsk ? <Btn small title={$t(K + 'ask', 'Ask for this vehicle')} onPress={() => navigation.navigate('TravelItem', { kind: 'vehicle', id: v.id })} /> : null}
          {v.shop.message ? <Btn small kind={d.canAsk ? 'ghost' : undefined} icon="chat" title={$t(K + 'write', 'Write to the shop')} disabled={busy} onPress={() => write(v)} /> : null}</View> : null}</Card>)}
      {d ? <Text style={[T.small, { color: C.inkSoft, marginTop: S.sm }]}>{d.note}</Text> : null}</>}
  </Screen>{toast}</View>;
}
