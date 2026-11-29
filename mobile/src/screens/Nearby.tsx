// Nearby (Resonance Radius, v7 Google Maps): opt-in discovery of PUBLIC posts tagged near you.
// Location is read only after the user taps "Show what's near me", rounded to ~1 km, and never stored; results show whole-km
// distances only (the server strips coordinates). No people are listed — only public posts with a place.
import { Drop } from '../lib/motionKit';
import React, { useRef, useState } from 'react';
import { View, Text, ActivityIndicator } from 'react-native';
import * as Location from 'expo-location';
import { C, S, T } from '../theme/tokens';
import { Screen, Header, Card, Btn, Chip, Tag } from '../components/UI';
import { PostCard } from './Social';
import { call, online } from '../lib/api';

const RADII = [1, 3, 5, 10, 25];
type Item = any & { distanceKm: number };

export function Nearby({ navigation }: any) {
  const [radius, setRadius] = useState(5); const [pos, setPos] = useState<{ lat: number; lng: number } | null>(null);
  const [items, setItems] = useState<Item[] | null>(null); const [next, setNext] = useState<number | null>(null);
  const [busy, setBusy] = useState(false); const [err, setErr] = useState('');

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
    setErr('');
    const perm = await Location.requestForegroundPermissionsAsync();
    if (!perm.granted) { setErr('Location permission is off. Nearby needs it only while you use this screen — everything else works without it.'); return; }
    setBusy(true);
    try {
      const c = await Location.getCurrentPositionAsync({ accuracy: Location.Accuracy.Balanced });
      const p = { lat: Math.round(c.coords.latitude * 100) / 100, lng: Math.round(c.coords.longitude * 100) / 100 }; setPos(p); await load(p, radius);
    } catch { setErr("Couldn't get your location. Try again in a moment."); setBusy(false); }
  };
  const pickRadius = (r: number) => { if (r === radius) return; setRadius(r); setNext(null); if (pos) load(pos, r); };

  const pull = async () => { if (!pos) return; const my = ++gen.current; const d = await call<{ items: Item[]; nextCursor: number | null }>('GET', `/places/nearby?lat=${pos.lat}&lng=${pos.lng}&radiusKm=${radius}&cursor=0`); if (my !== gen.current) return; setItems(d.items); setNext(d.nextCursor); setErr(''); setBusy(false); };
  return (
    <Screen onRefresh={pos ? pull : undefined}>
      <Header title="Nearby" sub="Public posts tagged around you" />
      {!online() ? <Text style={T.small}>Sign in to see what’s nearby.</Text> : !pos ? (
        <Card>
          <Text style={T.h3}>See what’s happening around you</Text>
          <Text style={[T.small, { marginTop: S.xs }]}>We use your approximate area (about 1 km) only while this screen is open. Nothing is saved, and nobody can see where you are.</Text>
          <Drop motionKey="glow.nearby" style={{ marginTop: S.md }}><Btn title={busy ? 'Locating…' : 'Show what’s near me'} icon="pin" onPress={start} disabled={busy} /></Drop>
        </Card>) : (
        <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: S.sm, marginBottom: S.md }}>
          {RADII.map(r => <Chip key={r} label={`${r} km`} active={radius === r} onPress={() => pickRadius(r)} />)}
        </View>)}
      {err ? <Text style={[T.small, { color: C.danger, marginTop: S.md }]}>{err}</Text> : null}
      {busy && !items ? <ActivityIndicator color={C.violet} style={{ marginTop: S.xl }} /> : null}
      {items && !items.length && !busy ? <Text style={[T.small, { textAlign: 'center', marginTop: S.xl }]}>No public posts tagged within {radius} km yet. Try a wider radius.</Text> : null}
      {items?.map(p => (
        <View key={p.id} style={{ marginBottom: S.md }}>
          <View style={{ flexDirection: 'row', marginBottom: S.xs }}><Tag label={`≈ ${p.distanceKm} KM${p.place ? ' · ' + String(p.place).toUpperCase() : ''}`} /></View>
          <PostCard p={p} navigation={navigation} />
        </View>))}
      {next != null && pos ? <Btn kind="ghost" title={busy ? 'Loading…' : 'Load more'} disabled={busy} onPress={() => load(pos, radius, next)} /> : null}
    </Screen>
  );
}
