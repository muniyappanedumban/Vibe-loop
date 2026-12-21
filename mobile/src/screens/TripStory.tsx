// Route trip story maker (owner 21 Dec "all ok", preview DKUGhKpFVNdGVSPUrGXU3t; features.routeStory OFF). A person's own trip posts with a
// place become a moving loop map: the route draws itself, a marker in the chosen way of travelling runs along it, each stop shows its photo card,
// and the end card gives km, stops and days. Server: map_notes.py (/me/route-story/preview, /me/route-story). RAJI: "make my trip video" opens this.
import React, { useEffect, useMemo, useState } from 'react';
import { Image, Pressable, ScrollView, Text, View, useWindowDimensions } from 'react-native';
import Svg, { Circle, Path } from 'react-native-svg';
import { call } from '../lib/api';
import { t as $t, useConfig } from '../lib/config';
import { mediaUri } from '../lib/mediaUri';
import { useReduceMotion } from '../lib/motion';
import { T } from '../theme/tokens';
import { Icon } from '../components/Icon';
import { Btn, Chip, Screen, Header, useToast } from '../components/UI';

export type Mode = 'car' | 'bike' | 'train' | 'bus' | 'flight' | 'walk' | 'boat' | 'metro' | 'cycle' | 'auto';
export type Stop = { id: string; lat: number; lng: number; place?: string | null; photo?: string | null; at: number };
export type TripStoryData = { mode: Mode; stops: Stop[]; km: number; days: number; title?: string | null };
/** each way of travelling has its own look: colour, line (dashes = rail, curve = flight) and marker */
export const LOOK: Record<Mode, { c: string; dash?: string; arc?: boolean; word: string }> = {
  car: { c: '#ffc400', word: 'Car' }, bike: { c: '#ff6a3d', word: 'Bike' }, train: { c: '#3aa0ff', dash: '10 6', word: 'Train' },
  bus: { c: '#00b37e', word: 'Bus' }, flight: { c: '#b18cff', arc: true, dash: '2 8', word: 'Flight' }, walk: { c: '#7ad151', dash: '3 6', word: 'Walk / trek' },
  boat: { c: '#00c2d1', word: 'Boat' }, metro: { c: '#ff4fa3', word: 'Metro' }, cycle: { c: '#ffd84a', word: 'Cycle' }, auto: { c: '#ffb000', word: 'Auto / taxi' },
};
export const MODES = Object.keys(LOOK) as Mode[];
const STOP_MS = 1800;   // how long each stop shows

/** pure: stops to screen points inside w×h with a margin; north up */
export function project(stops: { lat: number; lng: number }[], w: number, h: number, m = 28) {
  if (!stops.length) return [];
  const la = stops.map(s => s.lat), lo = stops.map(s => s.lng);
  const [a0, a1, o0, o1] = [Math.min(...la), Math.max(...la), Math.min(...lo), Math.max(...lo)];
  const k = Math.min((w - 2 * m) / Math.max(o1 - o0, 1e-4), (h - 2 * m) / Math.max(a1 - a0, 1e-4));
  const ox = (w - (o1 - o0) * k) / 2, oy = (h - (a1 - a0) * k) / 2;
  return stops.map(s => ({ x: ox + (s.lng - o0) * k, y: h - (oy + (s.lat - a0) * k) }));
}
/** pure: an SVG path through the points; flight bends each leg into an arc */
export function routePath(pts: { x: number; y: number }[], arc = false) {
  return pts.map((p, i) => { if (!i) return `M${p.x.toFixed(1)} ${p.y.toFixed(1)}`; const q = pts[i - 1];
    if (!arc) return `L${p.x.toFixed(1)} ${p.y.toFixed(1)}`; const mx = (q.x + p.x) / 2, my = (q.y + p.y) / 2 - Math.hypot(p.x - q.x, p.y - q.y) * 0.35;
    return `Q${mx.toFixed(1)} ${my.toFixed(1)} ${p.x.toFixed(1)} ${p.y.toFixed(1)}`; }).join(' ');
}

/** The moving map story; used in the maker and on the posted Drop (canvas.tripStory) */
export function TripStoryCard({ ts, h = 420 }: { ts: TripStoryData; h?: number }) {
  const { width } = useWindowDimensions(); const w = Math.min(width - 28, 480); const look = LOOK[ts.mode] ?? LOOK.car;
  const pts = useMemo(() => project(ts.stops, w, h - 90), [ts, w, h]); const d = routePath(pts, look.arc);
  const still = useReduceMotion(); const [at, setAt] = useState(0);   // one stop at a time; with Reduce Motion it stays on the last stop
  useEffect(() => { setAt(still ? ts.stops.length - 1 : 0); if (still) return; const h = setInterval(() => setAt(i => (i + 1) % ts.stops.length), STOP_MS); return () => clearInterval(h); }, [ts, still]);
  const s = ts.stops[at]; const p = pts[at]; const pct = Math.round(((at + 1) / ts.stops.length) * 100);
  return (
    <View style={{ width: w, height: h, borderRadius: 22, overflow: 'hidden', backgroundColor: '#11161d', alignSelf: 'center' }} accessibilityLabel={`${look.word} trip story: ${ts.km} km, ${ts.stops.length} stops`}>
      <Svg width={w} height={h - 90} style={{ position: 'absolute', top: 44 }}>
        <Path d={d} stroke={look.c + '55'} strokeWidth={6} fill="none" />
        <Path d={d} stroke={look.c} strokeWidth={4} fill="none" strokeDasharray={look.dash} strokeLinecap="round" />
        {p ? <Circle cx={p.x} cy={p.y} r={12} fill={look.c} stroke="#fff" strokeWidth={3} /> : null}
        {pts.map((q, i) => <Circle key={i} cx={q.x} cy={q.y} r={i === at ? 7 : 5} fill={i <= at ? '#fff' : '#ffffff66'} stroke="#11161d" strokeWidth={2} />)}
      </Svg>
      <View style={{ position: 'absolute', top: 10, left: 10, right: 10, backgroundColor: '#000a', borderRadius: 12, padding: 8, flexDirection: 'row', justifyContent: 'space-between' }}>
        <Text style={{ color: '#fff', fontWeight: '700' }} numberOfLines={1} adjustsFontSizeToFit>{$t('app.screens.TripStory.loop', 'Loop')} <Text style={{ color: look.c }}>{pct}%</Text> · {s?.place ?? ''}</Text>
        <Text style={{ color: '#fff' }}>{String(at + 1).padStart(2, '0')} / {String(ts.stops.length).padStart(2, '0')}</Text>
      </View>
      {s?.photo ? <View style={{ position: 'absolute', left: 12, bottom: 54, width: 120, backgroundColor: '#fff', padding: 6, paddingBottom: 20, transform: [{ rotate: '-4deg' }] }}>
        <Image source={{ uri: mediaUri(s.photo)! }} style={{ width: '100%', height: 90 }} /><Text style={{ fontSize: 12, fontWeight: '700', color: '#14161a' }} numberOfLines={1} adjustsFontSizeToFit>{String(at + 1).padStart(2, '0')} / {s.place ?? ''}</Text></View> : null}
      <View style={{ position: 'absolute', left: 0, right: 0, bottom: 0, backgroundColor: '#000c', padding: 10 }}>
        <Text style={{ color: '#fff', fontWeight: '800', fontSize: 18 }} numberOfLines={1} adjustsFontSizeToFit>{ts.title || `${ts.km} km · ${ts.stops.length} ${$t('app.screens.TripStory.stops', 'stops')}`}</Text>
        <Text style={{ color: look.c }}>{look.word} · {ts.days} {$t('app.screens.TripStory.days', 'days')}</Text>
      </View>
    </View>
  );
}

export function TripStory({ navigation, route }: any) {
  const { toast, show } = useToast(); const modes: string[] = useConfig(c => (c.cfg as any).defaults?.travel?.routeModes) ?? MODES;
  const [days, setDays] = useState<number>(Number(route?.params?.days) || 3); const [mode, setMode] = useState<Mode>(MODES.includes(route?.params?.mode) ? route.params.mode : 'car');
  const [ts, setTs] = useState<TripStoryData | null>(null); const [order, setOrder] = useState<string[]>([]); const [busy, setBusy] = useState(false);
  const body = () => ({ fromAt: Date.now() - days * 86400000, toAt: Date.now(), mode, order });
  const load = (o = order) => { setBusy(true); call<TripStoryData>('POST', '/me/route-story/preview', { ...body(), order: o }).then(r => { setTs(r); if (!o.length) setOrder(r.stops.map(x => x.id)); })
    .catch(e => { setTs(null); show(e?.message ?? 'Could not make the story', 'err'); }).finally(() => setBusy(false)); };
  useEffect(() => { setOrder([]); load([]); }, [days, mode]);
  const drop = (id: string) => { const o = order.filter(x => x !== id); setOrder(o); load(o); };
  const up = (i: number) => { if (!i) return; const o = [...order]; [o[i - 1], o[i]] = [o[i], o[i - 1]]; setOrder(o); load(o); };
  const post = () => { setBusy(true); call<{ id: string }>('POST', '/me/route-story', body()).then(r => { show($t('app.screens.TripStory.posted', 'Your trip story is posted')); navigation.navigate('PostDetail', { id: r.id }); })
    .catch(e => show(e?.message ?? 'Not posted', 'err')).finally(() => setBusy(false)); };
  return (
    <Screen><Header title={$t('app.screens.TripStory.title', 'Trip story')} onBack={() => navigation.goBack()} />
      <ScrollView contentContainerStyle={{ padding: 14, gap: 12 }}>
        <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 6 }}>{[1, 3, 7, 14, 31].map(n => <Chip key={n} label={`${n} ${$t('app.screens.TripStory.days', 'days')}`} active={days === n} onPress={() => setDays(n)} />)}</View>
        <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 6 }}>{MODES.filter(m => modes.includes(m)).map(m => <Chip key={m} label={LOOK[m].word} active={mode === m} onPress={() => setMode(m)} />)}</View>
        {ts ? <TripStoryCard ts={ts} /> : <Text style={T.body}>{busy ? $t('app.screens.TripStory.making', 'Making your story…') : $t('app.screens.TripStory.none', 'Post at least two photos with a place on your trip, then come back.')}</Text>}
        {ts?.stops.map((s, i) => <View key={s.id} style={{ flexDirection: 'row', alignItems: 'center', gap: 8 }}>
          <Text style={[T.body, { flex: 1 }]} numberOfLines={1} adjustsFontSizeToFit>{String(i + 1).padStart(2, '0')} · {s.place ?? `${s.lat}, ${s.lng}`}</Text>
          <Pressable accessibilityRole="button" accessibilityLabel={$t('app.screens.TripStory.earlier', 'Move earlier')} onPress={() => up(i)} hitSlop={10} style={{ minHeight: 44, justifyContent: 'center', paddingHorizontal: 8 }}><View style={{ transform: [{ rotate: '-90deg' }] }}><Icon name="chevron" size={20} /></View></Pressable>
          <Pressable accessibilityRole="button" accessibilityLabel={$t('app.screens.TripStory.hide', 'Leave this stop out')} onPress={() => drop(s.id)} hitSlop={10} style={{ minHeight: 44, justifyContent: 'center', paddingHorizontal: 8 }}><Icon name="close" size={20} /></Pressable>
        </View>)}
        {ts ? <Btn title={$t('app.screens.TripStory.post', 'Post trip story')} icon="send" disabled={busy} onPress={post} /> : null}
      </ScrollView>{toast}
    </Screen>
  );
}
