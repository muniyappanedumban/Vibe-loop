// Entrance, parking and pickup point of a store, and the way kept with a booking (server: backend/app/shop_arrive.py; switches arriveSpots and bookingWay, OFF).
// VisitWay: on the customer's own booking. ArriveSetup: the store points at its places, under "What people can book".
import React, { useCallback, useEffect, useState } from 'react';
import { Text, View } from 'react-native';
import { useNavigation } from '@react-navigation/native';
import { S, T } from '../theme/tokens';
import { Btn, Card, Field, LoadState } from '../components/UI';
import { LocationPicker } from '../components/LocationPicker';
import { WayButton } from '../components/WayButton';
import { call } from '../lib/api';
import { t as $t } from '../lib/config';
import { useTravelOn } from '../lib/travel';
import { whenOf } from '../lib/shopBookRules';
import { BY, minutes, type By, type Way } from '../lib/tripRoute';
import { leaveNow, SPOTS, wayBody, type Spot, type SpotKey, type Visit } from '../lib/arrive';

const K = 'app.shop.Arrive.';
const nameOf = (k: SpotKey) => (k === 'entrance' ? $t(K + 'entrance', 'Entrance') : k === 'parking' ? $t(K + 'parking', 'Parking') : $t(K + 'pickup', 'Pickup point'));

/** From the map: this way is kept with the booking it was opened from. */
export async function keepWay(id: string, w: Way, by: By): Promise<void> { await call('PUT', `/shop/bookings/${encodeURIComponent(id)}/way`, wayBody(w, by)); }

export function VisitWay({ j, name, busy, onDrop }: { j: Visit & { id: string }; name: string; busy: boolean; onDrop: () => void }) {
  const nav = useNavigation<any>(), map = useTravelOn('travelMap', 'glow'), w = j.way, by = w ? BY.find(b => b.key === w.by) : null, has = SPOTS.filter(k => j.spots?.[k]);
  return <View style={{ gap: S.xs, marginBottom: S.sm }}>
    {w ? <><Text style={T.h3}>{leaveNow(w.leaveAt, Date.now()) ? $t(K + 'leave_now', 'Leave now') : $t(K + 'leave_at', 'Leave at {t}').replace('{t}', whenOf(w.leaveAt))}</Text>
      <Text style={T.small}>{[by ? $t('app.components.MapRoute.' + by.key, by.name) : '', `${w.km} km`, $t(K + 'about', 'about {m}').replace('{m}', minutes(w.min)), $t(K + 'no_traffic', 'without traffic')].filter(Boolean).join(' · ')}</Text></> : null}
    {has.map((k, i) => { const p = j.spots?.[k]; return p ? <View key={k} style={{ gap: S.xs }}><Text style={T.body}>{[nameOf(k), p.note].filter(Boolean).join(': ')}</Text><WayButton noChoice={i < has.length - 1} to={{ lat: p.lat, lng: p.lng, name: `${name}, ${nameOf(k)}` }} title={$t(K + 'way_to', 'Way to: {p}').replace('{p}', nameOf(k))} /></View> : null; })}
    <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: S.sm }}>
      {j.goal && map ? <Btn small kind="ghost" icon="compass" title={w ? $t(K + 'other_way', 'Another way') : $t(K + 'plan', 'Plan the way')} onPress={() => nav.navigate('CityMap', { ...j.goal, routeTo: { ...j.goal, name }, booking: j.id })} /> : null}
      {w ? <Btn small kind="ghost" title={$t(K + 'drop', 'Take the way off')} disabled={busy} onPress={onDrop} /> : null}</View>
  </View>;
}

type Page = { at: { lat: number; lng: number } | null; spots: Partial<Record<SpotKey, Spot>>; near: number };
export function ArriveSetup({ sid, show }: { /** ready for an address */ sid: string; show: (m: string, kind?: any) => void }) {
  const [d, setD] = useState<Page | null>(null), [err, setErr] = useState<string | null>(null), [pick, setPick] = useState<SpotKey | null>(null), [busy, setBusy] = useState(false), [dirty, setDirty] = useState(false);
  const load = useCallback(() => { setErr(null); call<Page>('GET', `/shop/stores/${sid}/arrive`).then(x => { setD(x); setDirty(false); }).catch(e => setErr(e?.message ?? $t(K + 'failed', 'Not done. Try again.'))); }, [sid]); useEffect(load, [load]);
  const put = (k: SpotKey, v: Spot | undefined) => { setD(x => { if (!x) return x; const spots = { ...x.spots }; if (v) spots[k] = v; else delete spots[k]; return { ...x, spots }; }); setDirty(true); };
  const save = async () => { if (!d || busy) return; setBusy(true); try { setD(await call<Page>('PUT', `/shop/stores/${sid}/arrive`, d.spots)); setDirty(false); show($t(K + 'saved', 'Saved')); } catch (e: any) { show(e?.message ?? $t(K + 'failed', 'Not done. Try again.'), 'err'); } finally { setBusy(false); } };
  const now = pick ? d?.spots[pick] ?? d?.at : null;
  return <Card style={{ marginTop: S.lg, gap: S.sm }}>
    <Text style={T.h3} accessibilityRole="header">{$t(K + 'title', 'How people find you')}</Text>
    {!d ? <LoadState loading={!err} err={err ?? undefined} onRetry={load} /> : !d.at ? <Text style={T.body}>{$t(K + 'no_place', 'Set your store’s place on the map first, in the store’s details.')}</Text> : <>
      <Text style={T.small}>{$t(K + 'why', 'People with a booking see these points. Each lies within {n} km of the store.').replace('{n}', String(d.near))}</Text>
      {SPOTS.map(k => { const p = d.spots[k]; return <View key={k} style={{ gap: S.xs }}>
        <Text style={T.body}>{`${nameOf(k)}: ${p ? $t(K + 'set', 'on the map') : $t(K + 'not_set', 'not set')}`}</Text>
        {p ? <Field label={$t(K + 'note', 'A few words, like Blue gate beside the bank')} value={p.note} maxLength={120} onChangeText={note => put(k, { ...p, note })} /> : null}
        <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: S.sm }}><Btn small kind="ghost" icon="pin" title={p ? $t(K + 'move', 'Move it') : $t(K + 'show_it', 'Show it on the map')} onPress={() => setPick(k)} />{p ? <Btn small kind="ghost" title={$t(K + 'remove', 'Remove')} onPress={() => put(k, undefined)} /> : null}</View></View>; })}
      <Btn title={$t(K + 'save', 'Save these points')} disabled={busy || !dirty} onPress={save} /></>}
    {pick && now ? <LocationPicker exact visible current={{ place: nameOf(pick), lat: now.lat, lng: now.lng, approximate: false }} onClose={() => setPick(null)} onPick={p => { const k = pick; setPick(null); if (p?.approximate) show($t(K + 'too_rough', 'This is only roughly the area. Search the place or move the pin to the exact spot.'), 'err'); else if (p?.lat != null && p.lng != null) put(k, { lat: p.lat, lng: p.lng, note: d?.spots[k]?.note ?? '' }); else if (p) show($t(K + 'no_point', 'Choose a place from the list or move the pin.'), 'err'); }} /> : null}
  </Card>;
}
