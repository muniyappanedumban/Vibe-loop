// Route trip story maker (owner 21 Dec "all ok", preview DKUGhKpFVNdGVSPUrGXU3t; features.routeStory OFF). A person's own trip posts with a
// place become a moving loop map: the route draws itself, a marker in the chosen way of travelling runs along it, each stop shows its photo card,
// and the end card gives km, stops and days. Server: map_notes.py (/me/route-story/preview, /me/route-story). RAJI: "make my trip video" opens this.
import { arrows } from '../lib/rtlRules';
import { turn } from '../lib/rtl';
import React, { useEffect, useMemo, useState } from 'react';
import { Image, Pressable, ScrollView, Text, TextInput, View, useWindowDimensions } from 'react-native';
import Svg, { Circle, Path } from 'react-native-svg';
import { call } from '../lib/api';
import { t as $t, useConfig, useSwitch } from '../lib/config';
import { saveFile } from '../lib/savePng';
import { FACT_WORDS, StepsAsk, TripFactCards } from '../components/TripFacts';
import { mediaUri } from '../lib/mediaUri';
import { useReduceMotion } from '../lib/motion';
import { AskRajiBtn } from '../components/AskRajiBtn';
import { TripLineCard } from '../components/TripLine';
import { KIND_WORDS, type LineKind, kindOf, kindsOffered, mostDays } from '../lib/tripLine';
import { T } from '../theme/tokens';
import { Icon } from '../components/Icon';
import { Btn, Chip, LoadError, Screen, Header, useToast } from '../components/UI';

export type Mode = 'car' | 'bike' | 'train' | 'bus' | 'flight' | 'walk' | 'boat' | 'metro' | 'cycle' | 'auto';
export type Stop = { id: string; lat: number; lng: number; place?: string | null; photo?: string | null; at: number; note?: string; with?: string[]; rain?: number };
export type TripStoryData = { mode: Mode; stops: Stop[]; km: number; days: number; title?: string | null; cards?: string[]; cover?: string | null; facts?: Record<string, any>; /** 27 Dec: the travel timeline kinds (lib/tripLine); none = the loop map */ kind?: LineKind };
/** each way of travelling has its own look: colour, line (dashes = rail, curve = flight) and marker */
export const LOOK: Record<Mode, { c: string; dash?: string; arc?: boolean; word: string }> = {
  car: { c: '#ffc400', word: 'Car' }, bike: { c: '#ff6a3d', word: 'Bike' }, train: { c: '#3aa0ff', dash: '10 6', word: 'Train' },
  bus: { c: '#00b37e', word: 'Bus' }, flight: { c: '#b18cff', arc: true, dash: '2 8', word: 'Flight' }, walk: { c: '#7ad151', dash: '3 6', word: 'Walk / trek' },
  boat: { c: '#00c2d1', word: 'Boat' }, metro: { c: '#ff4fa3', word: 'Metro' }, cycle: { c: '#ffd84a', word: 'Cycle' }, auto: { c: '#ffb000', word: 'Auto / taxi' },
};
export const MODES = Object.keys(LOOK) as Mode[];
const STOP_MS = 1800;   // how long each stop shows
/** pure, "pace" card: a long leg (hours between posts) gets a little more time, a short one less; without the card every stop is the same */
export function legMs(ts: { stops: { at: number }[]; cards?: string[] }, i: number) {
  if (!ts.cards?.includes('pace') || i + 1 >= ts.stops.length) return STOP_MS;
  const hrs = Math.max(0, (ts.stops[i + 1].at - ts.stops[i].at) / 3600000); return Math.round(STOP_MS * Math.min(2, Math.max(0.6, 0.6 + hrs / 6)));
}
export const CARD_WORDS: Record<string, string> = { board: 'Station board', days: 'Day strip', photos: 'Photo strip', ticket: 'Ticket cover', stamps: 'Place stamps', totals: 'Trip in numbers',
  crew: 'Who came', notes: 'My stop notes', rain: 'Rain and roads', hideHome: 'Hide home', pace: 'Real pace', night: 'Night look' };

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
  useEffect(() => { setAt(still ? ts.stops.length - 1 : 0); if (still) return; let i = 0, h: any; const next = () => { i = (i + 1) % ts.stops.length; setAt(i); h = setTimeout(next, legMs(ts, i)); }; h = setTimeout(next, legMs(ts, 0)); return () => clearTimeout(h); }, [ts, still]);
  const s = ts.stops[at]; const p = pts[at]; const pct = Math.round(((at + 1) / ts.stops.length) * 100);
  return (
    <View style={{ width: w, height: h, borderRadius: 22, overflow: 'hidden', backgroundColor: ts.cards?.includes('night') ? '#05070b' : '#11161d', alignSelf: 'center' }} accessibilityLabel={`${look.word} trip story: ${ts.km} km, ${ts.stops.length} stops`}>
      <Svg width={w} height={h - 90} style={{ position: 'absolute', top: 44 }}>
        <Path d={d} stroke={look.c + '55'} strokeWidth={6} fill="none" />
        <Path d={d} stroke={look.c} strokeWidth={4} fill="none" strokeDasharray={look.dash} strokeLinecap="round" />
        {p ? <Circle cx={p.x} cy={p.y} r={12} fill={look.c} stroke="#fff" strokeWidth={3} /> : null}
        {pts.map((q, i) => <Circle key={i} cx={q.x} cy={q.y} r={i === at ? 7 : 5} fill={i <= at ? '#fff' : '#ffffff66'} stroke="#11161d" strokeWidth={2} />)}
      </Svg>
      <View style={{ position: 'absolute', top: 10, left: 10, right: 10, backgroundColor: '#000a', borderRadius: 12, padding: 8, flexDirection: 'row', justifyContent: 'space-between' }}>
        <Text style={{ flexShrink: 1, color: '#fff', fontWeight: '700' }} numberOfLines={1} adjustsFontSizeToFit>{$t('app.screens.TripStory.loop', 'Loop')} <Text style={{ color: look.c }}>{pct}%</Text> · {s?.place ?? ''}</Text>
        <Text style={{ color: '#fff' }}>{String(at + 1).padStart(2, '0')} / {String(ts.stops.length).padStart(2, '0')}</Text>
      </View>
      {s?.photo ? <View style={{ position: 'absolute', left: 12, bottom: 54, width: 120, backgroundColor: '#fff', padding: 6, paddingBottom: 20, transform: [{ rotate: '-4deg' }] }}>
        <Image source={{ uri: mediaUri(s.photo)! }} style={{ width: '100%', height: 90, backgroundColor: 'rgba(20,22,26,0.08)' }} /><Text style={{ fontSize: 12, fontWeight: '700', color: '#14161a' }} numberOfLines={1} adjustsFontSizeToFit>{String(at + 1).padStart(2, '0')} / {s.place ?? ''}</Text></View> : null}
      <View style={{ position: 'absolute', left: 0, right: 0, bottom: 0, backgroundColor: '#000c', padding: 10 }}>
        <Text style={{ color: '#fff', fontWeight: '800', fontSize: 18 }} numberOfLines={1} adjustsFontSizeToFit>{ts.title || `${ts.km} km · ${ts.stops.length} ${$t('app.screens.TripStory.stops', 'stops')}`}</Text>
        <Text style={{ color: look.c }}>{look.word} · {ts.days} {$t('app.screens.TripStory.days', 'days')}</Text>
      </View>
    </View>
  );
}

/** The story in the kind it was made in: the loop map, or one of the four timelines (owner 27 Dec). One place decides, for the maker and for the posted Drop. */
export function TripStoryView({ ts }: { ts: TripStoryData }) { const k = kindOf(ts.kind); return k === 'loop' ? <TripStoryCard ts={ts} /> : <TripLineCard ts={ts} kind={k} />; }

const hm = (t: number) => { const d = new Date(t); return `${String(d.getHours()).padStart(2, '0')}:${String(d.getMinutes()).padStart(2, '0')}`; };
/** The story cards under the map (each one an admin-allowed choice of the person; owner 21 Dec travel-mode ideas) */
export function TripCards({ ts }: { ts: TripStoryData }) {
  const c = ts.cards ?? []; const look = LOOK[ts.mode] ?? LOOK.car; const box = { backgroundColor: '#11161d', borderRadius: 16, padding: 12, gap: 6 } as const; const w = { color: '#fff' } as const;
  const named = ts.stops.filter(s => s.place); const day0 = new Date(ts.stops[0]?.at ?? 0).setHours(0, 0, 0, 0);
  return <View style={{ gap: 10 }}>
    {c.includes('ticket') && ts.cover ? <View style={[box, { borderStyle: 'dashed', borderWidth: 2, borderColor: look.c }]}><Text style={[w, { fontWeight: '800', fontSize: 18 }]}>{ts.cover}</Text><Text style={{ color: look.c }}>{arrows(`${named[0]?.place ?? ''} → ${named[named.length - 1]?.place ?? ''}`)}</Text></View> : null}
    {c.includes('totals') ? <View style={[box, { flexDirection: 'row', justifyContent: 'space-around' }]}>{[[ts.km, 'km'], [ts.stops.length, $t('app.screens.TripStory.stops', 'stops')], [ts.days, $t('app.screens.TripStory.days', 'days')]].map(([n, l]) => <View key={String(l)} style={{ alignItems: 'center' }}><Text style={{ color: look.c, fontSize: 28, fontWeight: '800' }}>{n}</Text><Text style={w}>{l}</Text></View>)}</View> : null}
    {c.includes('board') ? <View style={box}>{ts.stops.map((s, i) => <View key={s.id} style={{ flexDirection: 'row', gap: 10 }}><Text style={{ color: look.c, fontVariant: ['tabular-nums'] }}>{hm(s.at)}</Text><Text style={[w, { flex: 1 }]} numberOfLines={1} adjustsFontSizeToFit>{s.place ?? '—'}</Text>{c.includes('rain') && s.rain ? <Text style={{ color: '#3aa0ff' }}>{$t('app.screens.TripStory.rain_n', '{n} rain posts').replace('{n}', String(s.rain))}</Text> : null}</View>)}</View> : null}
    {c.includes('days') ? <View style={[box, { flexDirection: 'row', flexWrap: 'wrap' }]}>{Array.from({ length: ts.days }, (_, d) => { const n = ts.stops.filter(s => Math.floor((s.at - day0) / 86400000) === d); const night = n.filter(s => { const h = new Date(s.at).getHours(); return h < 6 || h >= 19; }).length;
      return <View key={d} style={{ flex: 1, minWidth: 60, padding: 6, borderRadius: 8, backgroundColor: night > n.length / 2 ? '#1d2440' : '#2a2f1d' }}><Text style={w}>{$t('app.screens.TripStory.day_n', 'Day {n}').replace('{n}', String(d + 1))}</Text><Text style={{ color: look.c }}>{n.length}</Text></View>; })}</View> : null}
    {c.includes('photos') ? <ScrollView horizontal contentContainerStyle={{ gap: 8 }}>{ts.stops.filter(s => s.photo).map(s => <Image key={s.id} source={{ uri: mediaUri(s.photo)! }} style={{ width: 120, height: 90, borderRadius: 8, backgroundColor: 'rgba(20,22,26,0.08)' }} accessibilityLabel={s.place ?? ''} />)}</ScrollView> : null}
    {c.includes('stamps') ? <View style={[box, { flexDirection: 'row', flexWrap: 'wrap', gap: 8 }]}>{[...new Set(named.map(s => s.place!))].map(p => <View key={p} style={{ borderWidth: 2, borderColor: look.c, borderRadius: 40, paddingHorizontal: 12, paddingVertical: 6, transform: [{ rotate: '-6deg' }] }}><Text style={{ color: look.c, fontWeight: '800' }}>{p}</Text></View>)}</View> : null}
    {c.includes('crew') ? <View style={box}><Text style={{ color: look.c }}>{$t('app.screens.TripStory.with', 'On this trip')}</Text><Text style={w}>{[...new Set(ts.stops.flatMap(s => s.with ?? []))].map(x => '@' + x).join('  ') || '—'}</Text></View> : null}
    {c.includes('notes') ? <View style={box}>{ts.stops.filter(s => s.note).map((s, i) => <Text key={s.id} style={w}>{String(i + 1).padStart(2, '0')} · {s.note}</Text>)}</View> : null}
  </View>;
}

export function TripStory({ navigation, route }: any) {
  const { toast, show } = useToast(); const modes: string[] = useConfig(c => (c.cfg as any).defaults?.travel?.routeModes) ?? MODES;
  const kinds = kindsOffered(useConfig(c => (c.cfg as any).defaults?.travel?.routeKinds)); const [kind, setKind0] = useState<LineKind>(() => { const k = kindOf(route?.params?.kind); return kinds.includes(k) ? k : kinds[0]; });
  const setKind = (k: LineKind) => { setKind0(k); if (days > mostDays(k)) setDays(mostDays(k)); };      // the loop map is one trip of up to 31 days
  const [days, setDays] = useState<number>(Number(route?.params?.days) || 3); const [mode, setMode] = useState<Mode>(MODES.includes(route?.params?.mode) ? route.params.mode : 'car');
  const [ts, setTs] = useState<TripStoryData | null>(null); const [order, setOrder] = useState<string[]>([]); const [busy, setBusy] = useState(false); const allowed: string[] = useConfig(c => (c.cfg as any).defaults?.travel?.routeCards) ?? Object.keys(CARD_WORDS); const [cards, setCards] = useState<string[]>(['totals', 'hideHome']); const [cover, setCover] = useState('');
  const [steps, setSteps] = useState<number | null>(null); const [no, setNo] = useState<string | null>(null);      // could not be asked: not the same as "too few photos"
  const body = () => ({ fromAt: Date.now() - days * 86400000, toAt: Date.now(), mode, kind, order, cards, cover, ...(steps && cards.includes('steps') ? { steps } : {}) });
  const load = (o = order) => { setBusy(true); setNo(null); call<TripStoryData>('POST', '/me/route-story/preview', { ...body(), order: o }).then(r => { setTs(r); if (!o.length) setOrder(r.stops.map(x => x.id)); })
    .catch(e => { setTs(null); if (e?.status >= 400 && e.status < 500) show(e?.message ?? 'Could not make the story', 'err'); else setNo(e?.message ?? $t('app.ux6.load_failed', "Couldn't load this. Try again.")); }).finally(() => setBusy(false)); };
  useEffect(() => { setOrder([]); load([]); }, [days, mode, kind, cards.join(), steps]);
  const drop = (id: string) => { const o = order.filter(x => x !== id); setOrder(o); load(o); };
  const up = (i: number) => { if (!i) return; const o = [...order]; [o[i - 1], o[i]] = [o[i], o[i - 1]]; setOrder(o); load(o); };
  const post = () => { setBusy(true); call<{ id: string }>('POST', '/me/route-story', body()).then(r => { show($t('app.screens.TripStory.posted', 'Your trip story is posted')); navigation.navigate('PostDetail', { id: r.id }); })
    .catch(e => show(e?.message ?? 'Not posted', 'err')).finally(() => setBusy(false)); };
  // Trip story as a video file (routeStoryVideo, OFF): our server draws it from the person's own posts and gives back an mp4 to keep.
  const video = useSwitch('routeStoryVideo'); const factsOn = useSwitch('tripFacts');
  const saveVideo = () => { setBusy(true); call<{ mp4: string; left: number }>('POST', '/me/route-story/video', body(), 240000).then(async r => { if (await saveFile(r.mp4, 'trip-story', 'mp4', 'video/mp4')) show($t('app.screens.TripStory.saved', 'Video saved')); })
    .catch(e => show(e?.message ?? 'The video was not made', 'err')).finally(() => setBusy(false)); };
  return (
    <Screen><Header title={$t('app.screens.TripStory.title', 'Trip story')} onBack={() => navigation.goBack()} />
      <ScrollView keyboardShouldPersistTaps="handled" contentContainerStyle={{ padding: 14, gap: 12 }}>
        <AskRajiBtn about={$t('app.screens.TripStory.raji', 'Help me make my trip story video')} />
        {kinds.length > 1 ? <View style={{ gap: 6 }}><View accessibilityRole="radiogroup" style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 6 }}>{kinds.map(k => <Chip key={k} label={$t('app.screens.TripStory.kind_' + k, KIND_WORDS[k].name)} active={kind === k} onPress={() => setKind(k)} />)}</View>
          <Text style={T.small}>{$t('app.screens.TripStory.kind_does_' + kind, KIND_WORDS[kind].does)}</Text></View> : null}
        <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 6 }}>{[1, 3, 7, 14, 31, ...(kind === 'loop' ? [] : [90, 180, 365])].map(n => <Chip key={n} label={`${n} ${$t('app.screens.TripStory.days', 'days')}`} active={days === n} onPress={() => setDays(n)} />)}</View>
        <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 6 }}>{MODES.filter(m => modes.includes(m)).map(m => <Chip key={m} label={LOOK[m].word} active={mode === m} onPress={() => setMode(m)} />)}</View>
        <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 6 }}>{Object.keys(CARD_WORDS).filter(k => allowed.includes(k)).map(k => <Chip key={k} label={$t('app.screens.TripStory.card_' + k, CARD_WORDS[k])} active={cards.includes(k)} onPress={() => setCards(cards.includes(k) ? cards.filter(x => x !== k) : [...cards, k])} />)}</View>
        {factsOn ? <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 6 }}>{Object.keys(FACT_WORDS).filter(k => allowed.includes(k)).map(k => <Chip key={k} label={FACT_WORDS[k]()} active={cards.includes(k)} onPress={() => setCards(cards.includes(k) ? cards.filter(x => x !== k) : [...cards, k])} />)}</View> : null}
        {factsOn && cards.includes('steps') ? <StepsAsk onSteps={setSteps} /> : null}
        {cards.includes('ticket') ? <TextInput value={cover} onChangeText={setCover} onEndEditing={() => load()} maxLength={60} placeholder={$t('app.screens.TripStory.cover', 'Your ticket line, e.g. Coach S4, seat 32')} style={[T.body, { borderWidth: 1, borderColor: '#8886', borderRadius: 12, padding: 12, fontSize: 16 }]} /> : null}
        {ts ? <><TripStoryView ts={ts} /><TripCards ts={ts} /><TripFactCards facts={ts.facts} stops={ts.stops} /></> : no ? <LoadError msg={no} onRetry={() => load()} /> : <Text style={T.body}>{busy ? $t('app.screens.TripStory.making', 'Making your story…') : $t('app.screens.TripStory.none', 'Post at least two photos with a place on your trip, then come back.')}</Text>}
        {ts?.stops.map((s, i) => <View key={s.id} style={{ flexDirection: 'row', alignItems: 'center', gap: 8 }}>
          <Text style={[T.body, { flex: 1 }]} numberOfLines={1} adjustsFontSizeToFit>{String(i + 1).padStart(2, '0')} · {s.place ?? `${s.lat}, ${s.lng}`}</Text>
          <Pressable accessibilityRole="button" accessibilityLabel={$t('app.screens.TripStory.earlier', 'Move earlier')} onPress={() => up(i)} hitSlop={10} style={{ minHeight: 44, justifyContent: 'center', paddingHorizontal: 8 }}><View style={{ transform: [{ rotate: turn('-90deg') }] }}><Icon name="chevron" size={20} /></View></Pressable>
          <Pressable accessibilityRole="button" accessibilityLabel={$t('app.screens.TripStory.hide', 'Leave this stop out')} onPress={() => drop(s.id)} hitSlop={10} style={{ minHeight: 44, justifyContent: 'center', paddingHorizontal: 8 }}><Icon name="close" size={20} /></Pressable>
        </View>)}
        {ts ? <Btn title={$t('app.screens.TripStory.post', 'Post trip story')} icon="send" disabled={busy} onPress={post} /> : null}
        {ts && video && kind === 'loop' ? <Btn kind="ghost" title={$t('app.screens.TripStory.video', 'Save as video')} icon="download" disabled={busy} onPress={saveVideo} /> : null}
      </ScrollView>{toast}
    </Screen>
  );
}
