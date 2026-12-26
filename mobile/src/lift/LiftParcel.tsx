// Send a parcel with somebody on the way (owner 16 Dec; lift + liftParcels, OFF). The places, the time, the price and the yes are the same pieces as a lift's (screens/Lift, lift/where); here is only the parcel.
import { sayWith } from '../lib/sayWith';
import { vsp } from '../theme/tokens';
import React, { useState } from 'react';
import { Image, Text, View } from 'react-native';
import { Avatar, Btn, Card, Chip, Field, Header, LoadState, Row, Screen, Segmented, ToggleRow, useToast } from '../components/UI';
import { call } from '../lib/api';
import { t as $t, useFeature, useSwitch } from '../lib/config';
import { firstTime, starsLine, wayLine, type Found, type Going, type Home, type Kind, type Place } from '../lib/lift';
import { clockTime, date, inr } from '../lib/locale';
import { Book, When } from '../screens/Lift';
import { bold, failed, gap, head, useLoad, wrap } from '../screens/shop/bits';
import { S, T } from '../theme/tokens';
import { parcelPhoto } from './LiftProof';
import { EMPTY, kgOf, missing, parcelOf, type Form, type Missing, type ParcelRules } from './parcelRules';
import { FromTo } from './where';
import { TourSpot } from '../components/Tour';
import { ParcelHead } from './compact';

const K = 'app.lift.parcel.';
const SAY = (m: Missing, most?: number) => ({ size: $t(K + 'm_size', 'Choose a size.'), kg: $t(K + 'm_kg', 'Write about how heavy it is.'), heavy: $t(K + 'm_heavy', 'This size goes up to {n} kg.').replace('{n}', String(most ?? '')), what: $t(K + 'm_what', 'Write what it is.'),
  to: $t(K + 'm_to', 'Write who gets it.'), photo: $t(K + 'm_photo', 'Add a photo.'), allowed: $t(K + 'm_allowed', 'Say that nothing forbidden is inside.') })[m];

export function LiftParcel({ route, navigation }: any) {
  const compact = useFeature('lookCompact'), lift = useSwitch('lift'), part = useSwitch('liftParcels'), on = lift && part; const { toast, show } = useToast(); const say = (m: string) => show(m, 'err');
  const [from, setFrom] = useState<Place | null>(route?.params?.from ?? null), [to, setTo] = useState<Place | null>(route?.params?.to ?? null), [f, setF] = useState<Form>(EMPTY), [pic, setPic] = useState<string | null>(null), [busy, setBusy] = useState(false);
  const [plan, setPlan] = useState<'now' | 'later'>('now'), [at, setAt] = useState(() => firstTime(Date.now())), [found, setFound] = useState<Found | null>(null), [yes, setYes] = useState<{ k?: Kind; g?: Going } | null>(null);
  const { d, state } = useLoad(async () => on ? { rules: await call<ParcelRules>('GET', '/lift/parcels/rules'), home: await call<Home>('GET', from ? `/lift?lat=${from.lat}&lng=${from.lng}` : '/lift') } : null, [on, from?.lat, from?.lng]);
  const title = $t(K + 'title', 'Send a parcel'); if (!on) return <View style={{ flex: 1 }}><Screen><Header title={title} /><LoadState empty={$t(K + 'off', 'Sending parcels isn’t open here yet.')} /></Screen></View>;
  const set = (x: Partial<Form>) => { setF({ ...f, ...x }); setFound(null); }; const fresh = () => { setFound(null); setYes(null); };
  const can = !!d?.home.parts.includes('liftPlanned'), planned = can && plan === 'later'; const size = d?.rules.sizes.find(s => s.key === f.size); const no = d ? missing(f, d.rules) : null;
  const run = async (fn: () => Promise<unknown>) => { if (busy) return; setBusy(true); try { await fn(); } catch (e) { say(failed(e)); } setBusy(false); };
  const photo = (w: 'camera' | 'gallery') => run(async () => { const p = await parcelPhoto(w); if (p) { setPic(p.uri); set({ photo: p.url }); } });
  const look = () => run(async () => { const r = await call<Found>('POST', '/lift/search', { from, to, service: 'parcel', seats: 1, women: false, laterAt: planned ? at : null, kg: kgOf(f.kg) ?? 0 }); setFound({ ...r, people: r.people.filter(p => p.service === 'parcel'), services: r.services.filter(s => s.service === 'parcel') }); });
  const body = { from, to, seats: 1, women: false, laterAt: planned ? at : null, parcel: parcelOf(f) };
  if (yes && from && to) return <Book {...yes} body={body} offer={!!found?.offer} at={planned ? at : null} onBack={() => setYes(null)} onDone={(o: { id: string }) => { fresh(); navigation.replace('LiftOrder', { id: o.id }); }} />;
  const closed = !!d && (!d.rules.ready || (!!from && !d.home.services.some(s => s.key === 'parcel')));
  return <View style={{ flex: 1 }}><Screen><Header title={title} sub={$t(K + 'sub', 'Somebody on the way brings it')} />
    {compact ? <ParcelHead /> : null}<FromTo from={from} to={to} say={say} door set={b => { if ('from' in b) setFrom(b.from ?? null); if ('to' in b) setTo(b.to ?? null); fresh(); }} />
    {!d ? <View style={gap}>{state}</View> : closed ? <Card style={gap}><Text style={T.body}>{$t(K + 'not_here', 'Nobody brings parcels from this place yet.')}</Text></Card> : <>
      {can ? <Segmented style={gap} options={[{ key: 'now', label: $t('app.lift.now', 'Now') }, { key: 'later', label: $t('app.lift.plan', 'Plan a time') }]} value={plan} onChange={(k: 'now' | 'later') => { setPlan(k); fresh(); }} /> : null}{planned ? <When at={at} set={(x: number) => { setAt(x); fresh(); }} /> : null}
      <Card style={gap}><Text style={bold()}>{$t(K + 'size', 'How big is it?')}</Text><View style={[wrap, gap]}>{d.rules.sizes.map(s => <Chip key={s.key} label={$t(`${K}s_${s.key}`, s.name)} active={f.size === s.key} onPress={() => set({ size: s.key })} />)}</View>
        {size ? <Text style={[T.small, { marginTop: S.sm }]}>{`${$t(`${K}n_${size.key}`, size.note)}. ${$t(K + 'upto', 'Up to {n} kg').replace('{n}', String(size.kg))}`}</Text> : null}
        <Field label={$t(K + 'kg', 'About how heavy, in kg')} value={f.kg} onChangeText={kg => set({ kg })} keyboardType="decimal-pad" maxLength={6} />
        <Field label={$t(K + 'what', 'What is it?')} value={f.what} onChangeText={what => set({ what })} maxLength={80} placeholder={$t(K + 'what_eg', 'Books')} />
        <Field label={$t(K + 'to', 'Who gets it? First name')} value={f.to} onChangeText={x => set({ to: x })} maxLength={40} /><Text style={T.small}>{$t(K + 'to_note', 'The driver asks for this name at the door, and for the code you give them.')}</Text></Card>
      <Card style={gap}><Text style={bold()}>{$t(K + 'photo', 'A photo of it')}</Text><Text style={T.small}>{$t(K + 'photo_note', 'Only you and the driver you choose can open it.')}</Text>{pic ? <Image source={{ uri: pic }} accessibilityLabel={$t(K + 'photo', 'A photo of it')} style={{ width: 120, height: 120, borderRadius: 16, marginTop: S.sm }} /> : null}
        <View style={[wrap, gap]}><Btn small kind={pic ? 'ghost' : undefined} icon="camera" title={pic ? $t(K + 'again', 'Take it again') : $t(K + 'take', 'Take a photo')} disabled={busy} onPress={() => photo('camera')} /><Btn small kind="ghost" title={$t(K + 'gallery', 'From my photos')} disabled={busy} onPress={() => photo('gallery')} /></View></Card>
      <Card style={gap}><Text style={bold()}>{$t(K + 'never', 'Never in a parcel')}</Text><Text style={T.body}>{d.rules.never}</Text><ToggleRow label={$t(K + 'allowed', 'Nothing of this is inside')} value={f.allowed} onChange={allowed => set({ allowed })} /></Card>
      <TourSpot id="parcel.send"><Btn style={gap} icon="search" title={$t(K + 'find', 'Find somebody')} disabled={busy || !from || !to || !!no} onPress={look} /></TourSpot>{no ? <Text style={[T.small, gap, { textAlign: 'center' }]}>{SAY(no, size?.kg)}</Text> : null}
      {found ? <>{found.people.length ? <><Text style={head()}>{$t(K + 'on_way', 'Already going that way')}</Text>{found.people.map(p => <Card key={p.tripId} style={{ marginBottom: S.sm }}><View style={{ flexDirection: 'row', gap: S.md, alignItems: 'center' }}><Avatar name={p.name} uri={p.avatar} size={44} /><View style={{ flex: 1, minWidth: 0 }}><Text style={bold()}>{p.name}</Text><Text style={T.small}>{starsLine(p, $t)}</Text></View><Text style={bold()}>{inr(p.price)}</Text></View>
          <Text style={[T.body, { marginTop: S.sm }]}>{`${date(p.leaveAt, { weekday: 'short', day: 'numeric', month: 'short' })}, ${clockTime(p.leaveAt)}, ${sayWith($t('app.lift.to_word', '{y} to {x}'), p.to, p.from)}`}</Text><Btn small style={{ marginTop: S.sm, alignSelf: 'flex-start' }} title={$t('app.lift.see', 'See')} onPress={() => setYes({ g: p })} /></Card>)}</> : null}
        {found.services.map(k => <Card key="ask" style={[gap, { paddingVertical: vsp(4) }] as any}><Row icon="gift" title={$t(K + 'ask', 'Ask drivers near the start')} sub={[k.least === k.most ? inr(k.least) : sayWith($t('app.lift.to_word', '{y} to {x}'), inr(k.most), inr(k.least)), wayLine(k.km, k.minutes, k.about, $t), k.freeNow === 0 ? $t('app.lift.none_free', 'nobody free now') : ''].filter(Boolean).join(', ')} onPress={() => setYes({ k })} /></Card>)}
        {!found.people.length && !found.services.length ? <View style={gap}><LoadState empty={$t(K + 'none', 'Nobody goes that way right now. Try another time.')} /></View> : null}</> : null}</>}
  </Screen>{toast}</View>;
}
