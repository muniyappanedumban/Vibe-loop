// Nearby (Resonance Radius, v7 Google Maps): opt-in discovery of PUBLIC posts tagged near you.
// Location is read only after the user taps "Show what's near me", rounded to ~1 km, and never stored; results show whole-km
// distances only (the server strips coordinates). No people are listed — only public posts with a place.
import { ListLoading, EmptyNote } from '../components/ListStates';
import { t as $t } from '../lib/config';
import { askPlace } from '../lib/placePerm';
import { Drop } from '../lib/motionKit';
import React, { useRef, useState } from 'react';
import { View, Text, ActivityIndicator } from 'react-native';
import * as Location from 'expo-location';
import { C, S, T } from '../theme/tokens';
import { Screen, Header, Card, Btn, Chip, Tag } from '../components/UI';
import { MomentArt } from '../components/MomentArt';
import { PostCard } from './Social';
import { useWatch } from './useWatch';
import { call, online } from '../lib/api';
import { Mo } from '../lib/motionKit';

const RADII = [1, 3, 5, 10, 25];
/** The rings settle when the page opens; after that they answer the radius, with a stop of their own at the smallest. */
export const radiusArt = (r: number, moved: boolean) => (!moved ? 'both.moment_adsloc_61' : r === RADII[0] ? 'both.moment_adsloc_63' : 'both.moment_adsloc_62');
type Item = any & { distanceKm: number };

export function Nearby({ navigation }: any) {
  const [radius, setRadius] = useState(5); const [pos, setPos] = useState<{ lat: number; lng: number } | null>(null);
  const [items, setItems] = useState<Item[] | null>(null); const [next, setNext] = useState<number | null>(null);
  const [busy, setBusy] = useState(false); const [err, setErr] = useState(''); const [refused, setRefused] = useState(false); const [moved, setMoved] = useState(false);

  // Each fresh (cursor 0) load starts a new generation; responses from an older radius or an in-flight "Load more" are dropped.
  const gen = useRef(0);
  const load = async (p: { lat: number; lng: number }, r: number, cursor = 0) => {
    const my = cursor ? gen.current : ++gen.current;
    setBusy(true); setErr('');
    try {
      const d = await call<{ items: Item[]; nextCursor: number | null }>('GET', `/places/nearby?lat=${p.lat}&lng=${p.lng}&radiusKm=${r}&cursor=${cursor}`);
      if (my !== gen.current) return;
      setItems(x => (cursor && x ? [...x, ...d.items.filter(i => !x.some(y => y.id === i.id))] : d.items)); setNext(d.nextCursor);
    } catch (e: any) { if (my === gen.current) setErr(e.status === 403 ? 'Nearby is switched off right now.' : e.message); }
    finally { if (my === gen.current) setBusy(false); }
  };
  const start = async () => {
    setErr(''); setRefused(false);
    const perm = await askPlace(Location);
    if (!perm.granted) { setRefused(true); setErr('Location permission is off. Nearby needs it only while you use this screen — everything else works without it.'); return; }
    setBusy(true);
    try {
      const c = await Location.getCurrentPositionAsync({ accuracy: Location.Accuracy.Balanced });
      const p = { lat: Math.round(c.coords.latitude * 100) / 100, lng: Math.round(c.coords.longitude * 100) / 100 }; setPos(p); await load(p, radius);
    } catch { setErr("Couldn't get your location. Try again in a moment."); setBusy(false); }
  };
  const pickRadius = (r: number) => { if (r === radius) return; setRadius(r); setMoved(true); setNext(null); if (pos) load(pos, r); };

  const w = useWatch(navigation, { list: items ?? [], more: next != null && !!pos, loading: busy, failed: !!err, loadMore: () => { if (pos && next != null) load(pos, radius, next); } });
  return (
    <Screen>
      {w.view}
      <Header title={$t("app.screens.Nearby.nearby", "Nearby")} sub={$t("app.screens.Nearby.public_posts_tagged_around_you", "Public posts tagged around you")} />
      {!online() ? <Text style={T.small}>{$t("app.screens.Nearby.sign_in_to_see_what_s_nearby", "Sign in to see what’s nearby.")}</Text> : !pos ? (
        <Card>
          <MomentArt motionKey={busy ? 'both.moment_adsloc_49' : 'both.moment_adsloc_47'} />
          <Text style={T.h3}>{$t("app.screens.Nearby.see_what_s_happening_around_you", "See what’s happening around you")}</Text>
          <Text style={[T.small, { marginTop: S.xs }]}>{$t("app.screens.Nearby.we_use_your_approximate_area_about_1_km_", "We use your approximate area (about 1 km) only while this screen is open. Nothing is saved, and nobody can see where you are.")}</Text>
          <Drop motionKey="glow.nearby" style={{ marginTop: S.md }}><Btn title={busy ? 'Locating…' : 'Show what’s near me'} icon="pin" onPress={start} disabled={busy} /></Drop>
        </Card>) : (
        <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: S.sm, marginBottom: S.md }}>
          {RADII.map(r => <Mo key={r} motionKey="glow.r72_discover_search_radius_ring_expand" trigger={radius === r && radius}><Chip label={`${r} km`} active={radius === r} onPress={() => pickRadius(r)} /></Mo>)}
          <MomentArt motionKey={radiusArt(radius, moved)} trigger={radius} />
        </View>)}
      {err && refused ? <MomentArt motionKey="both.moment_adsloc_51" /> : null}
      {err ? <Text style={[T.small, { color: C.danger, marginTop: S.md }]} accessibilityLiveRegion="polite">{err}</Text> : null}
      {err && pos && !busy ? <Btn small kind="ghost" icon="undo" title={$t("app.components.UI.try_again", "Try again")} onPress={() => load(pos, radius)} style={{ alignSelf: 'flex-start', marginTop: S.sm }} /> : null}
      {busy && !items ? <ListLoading style={{ marginTop: S.xl }} /> : null}
      {items && !items.length && !busy ? <Text style={[T.small, { textAlign: 'center', marginTop: S.xl }]}>{$t("app.screens.Nearby.no_public_posts_tagged_within", "No public posts tagged within")} {radius} {$t("app.screens.Nearby.km_yet_try_a_wider_radius", "km yet. Try a wider radius.")}</Text> : null}
      {items?.map(p => (
        <View key={p.id} style={{ marginBottom: S.md }}>
          <View style={{ flexDirection: 'row', marginBottom: S.xs }}><Tag label={`≈ ${p.distanceKm} KM${p.place ? ' · ' + String(p.place).toUpperCase() : ''}`} /></View>
          <PostCard p={p} navigation={navigation} active={!w.open} onWatch={w.onWatch} onHide={w.onHide} />
        </View>))}
      {next != null && pos ? <Btn kind="ghost" title={busy ? 'Loading…' : 'Load more'} disabled={busy} onPress={() => load(pos, radius, next)} /> : null}
    </Screen>
  );
}
