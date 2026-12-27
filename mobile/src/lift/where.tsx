// "From" and "To" for lifts and parcels: where I am, or a searched place. Nothing is read before the person presses.
import { noGreen } from '../theme/skylineTheme';
import React, { useState } from 'react';
import * as Location from 'expo-location';
import { Pressable, Text, View } from 'react-native';
import { LocationPicker } from '../components/LocationPicker';
import { Btn, Card, Field } from '../components/UI';
import { Icon } from '../components/Icon';
import { t as $t } from '../lib/config';
import { placeNow } from '../lib/placeNow';
import { askPlace } from '../lib/placePerm';
import type { Place } from '../lib/lift';
import { bold, failed, wrap } from '../screens/shop/bits';
import { C, S, T } from '../theme/tokens';

/** The exact place, for a pick up: asked on a press, sent only with the search. */
export async function whereIAm(say: (m: string) => void): Promise<Place | null> {
  try {
    if (!(await askPlace(Location)).granted) { say($t('app.lift.no_place', 'LoopVib may not use your place. Search for it instead.')); return null; }
    const p = await placeNow(Location as any); if (!p) { say($t('app.shop.place_slow', 'Your place wasn’t found. Try again outside.')); return null; }
    return { lat: p.lat, lng: p.lng, name: p.name || $t('app.lift.here', 'Where I am') };
  } catch (e) { say(failed(e)); return null; }
}
function End({ dot, label, value, onPress }: { dot: string; label: string; value: Place | null; onPress: () => void }) {
  return <Pressable onPress={onPress} accessibilityRole="button" accessibilityLabel={`${label}: ${value?.name ?? $t('app.lift.choose_place', 'Choose a place')}`} style={{ flexDirection: 'row', alignItems: 'center', gap: S.md, minHeight: 52 }}>
    <View style={{ width: 12, height: 12, borderRadius: 6, backgroundColor: dot }} /><View style={{ flex: 1, minWidth: 0 }}><Text style={T.small}>{label}</Text><Text style={[bold(), !value && { color: C.inkSoft, fontWeight: '500' }]} numberOfLines={2}>{value?.name ?? $t('app.lift.choose_place', 'Choose a place')}</Text></View><Icon name="search" size={18} color={C.violet} /></Pressable>;
}
/** `door`: also ask for the gate or the door; only the driver who was chosen sees it. */
export function FromTo({ from, to, set, say, door }: { from: Place | null; to: Place | null; set: (b: { from?: Place | null; to?: Place | null }) => void; say: (m: string) => void; door?: boolean }) {
  const [pick, setPick] = useState<'from' | 'to' | null>(null); const [busy, setBusy] = useState(false); const now = pick === 'to' ? to : from;
  const here = async () => { if (busy) return; setBusy(true); const p = await whereIAm(say); setBusy(false); if (p) set({ from: p }); };
  return <Card><End dot={noGreen("#0B8A5A")} label={$t('app.lift.from', 'From')} value={from} onPress={() => setPick('from')} /><End dot="#C2253C" label={$t('app.lift.to', 'To')} value={to} onPress={() => setPick('to')} />
    <View style={[wrap, { marginTop: S.sm }]}><Btn small kind="ghost" icon="pin" title={$t('app.lift.use_here', 'From where I am')} disabled={busy} onPress={here} />{from && to ? <Btn small kind="ghost" title={$t('app.lift.turn', 'Turn around')} onPress={() => set({ from: to, to: from })} /> : null}</View>
    {door && from && to ? <View style={{ marginTop: S.md }}><Field label={$t('app.lift.door_from', 'Where exactly at the start, if you want')} placeholder={$t('app.lift.door_hint', 'Gate 2, next to the fruit shop')} value={from.text ?? ''} onChangeText={text => set({ from: { ...from, text } })} maxLength={300} /><Field label={$t('app.lift.door_to', 'Where exactly at the end, if you want')} value={to.text ?? ''} onChangeText={text => set({ to: { ...to, text } })} maxLength={300} /><Text style={T.small}>{$t('app.lift.door_note', 'Only the driver you choose sees this.')}</Text></View> : null}
    <LocationPicker exact visible={pick !== null} current={now ? { place: now.name, lat: now.lat, lng: now.lng, approximate: false } : null} onClose={() => setPick(null)} onPick={p => { const k = pick; setPick(null); if (!k) return; if (!p) { set({ [k]: null }); return; } if (p.lat == null || p.lng == null) { say($t('app.lift.no_point', 'This place isn’t on the map. Choose one from the list.')); return; } set({ [k]: { lat: p.lat, lng: p.lng, name: p.place } }); }} /></Card>;
}
