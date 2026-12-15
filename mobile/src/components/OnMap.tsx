// A place somebody wrote (a shop's address, an event, a plan, a job) opens on VibeMap. Server switch travelEverywhere (OFF) and the person's own switch for the same part.
// The server names the one public place the words mean, or only its area; what it doesn't know it says. Nothing about who looked is kept.
import React, { useState } from 'react';
import { Text, View } from 'react-native';
import { useNavigation } from '@react-navigation/native';
import { S, T } from '../theme/tokens';
import { Btn } from './UI';
import { moduleCall } from '../lib/api';
import { t as $t } from '../lib/config';
import { useTravelOn, type Side } from '../lib/travel';
import { writtenUrl, type Found } from '../lib/placeFind';

const call = moduleCall('social'); const K = 'app.components.OnMap.';
export function useVibeMapEverywhere(side: Side): boolean { const all = useTravelOn('travelEverywhere', side), map = useTravelOn('travelMap', side), names = useTravelOn('travelStreets', side); return all && map && names; }
export function OnMap({ place, side = 'glow' }: { place?: string | null; side?: Side }) {
  const on = useVibeMapEverywhere(side), nav = useNavigation<any>(); const [busy, setBusy] = useState(false), [say, setSay] = useState<string | null>(null); const url = writtenUrl(side, place);
  if (!on || !url) return null;
  const go = async () => { if (busy) return; setBusy(true); setSay(null);
    try { const r = await call<{ place: Found | null; areaOnly: boolean }>('GET', url); if (!r.place) setSay($t(K + 'none', 'This place isn’t on VibeMap yet.')); else { if (r.areaOnly) setSay($t(K + 'area', 'Only the area is known, so the map shows {name}.').replace('{name}', r.place.name)); nav.navigate('CityMap', { side, lat: r.place.lat, lng: r.place.lng, zoom: r.areaOnly ? 13 : 16, place: r.place }); } }
    catch (e: any) { setSay(e.message); } finally { setBusy(false); } };
  return <View style={{ marginTop: S.sm }}><Btn small kind="ghost" icon="pin" style={{ alignSelf: 'flex-start' }} title={busy ? '…' : $t(K + 'see', 'See on VibeMap')} disabled={busy} onPress={go} />{say ? <Text accessibilityLiveRegion="polite" style={[T.small, { marginTop: 4 }]}>{say}</Text> : null}</View>;
}
