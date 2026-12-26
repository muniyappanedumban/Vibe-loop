// The map that clears where you have been (features.exploreFog, OFF; owner yes 26 Dec 2026): India lies in a violet mist, and a square of about two kilometres clears when the person is there with the map open.
// The squares are kept on this phone only; our servers never get them. Nothing is followed while the map is closed. The admin decides about badges, about making a picture for others, and how long squares are kept.
import React, { useCallback, useEffect, useId, useMemo, useRef, useState } from 'react';
import { Animated, Image, PanResponder, Platform, Pressable, Text, View, useWindowDimensions } from 'react-native';
import Svg, { Circle, Defs, Ellipse, G, LinearGradient, Mask, Path, RadialGradient, Rect, Stop, Text as SvgText } from 'react-native-svg';
import { call } from '../lib/api';
import { buzz } from '../lib/comfort';
import { t as $t, useSwitch } from '../lib/config';
import { INDIA, TILE, pan, pinAt, tileUrl, tilesFor, world, zoomBy, type At, type MapInfo } from '../lib/cityMap';
import { confirm } from '../lib/dialog';
import { num } from '../lib/locale';
import { useReduceMotion } from '../lib/motion';
import { askPlace } from '../lib/placePerm';
import { savePng } from '../lib/savePng';
import { useTravelOn, type Side } from '../lib/travel';
import { Bar, Btn, Card, ToggleRow } from '../components/UI';
import { Icon, type IconName } from '../components/Icon';
import { Head, Note, Page, useDo, wrap } from '../ideas/kit';
import { isDark } from '../theme/appearance';
import { DUR, EASE } from '../theme/motionTokens';
import { C, S, T, vfs } from '../theme/tokens';
import { useChoice, useMost } from './choice';
import { add, badges, clear, earned, INDIA_VIEW, kept as keep, km, NO_MAP, readKept, sumsOf, viewOf, visit, type Fix, type Kept, type Seen } from './fog';
import { useKept } from './keep';

const K = 'app.engines.Mist.', abs = { position: 'absolute' as const, left: 0, top: 0 };
const place = (): any => { try { return require('expo-location'); } catch { return null; } };

export type Mist = { ready: boolean; k: Kept; put: (f: Kept | ((w: Kept) => Kept)) => void; me: At | null; /** squares that have just cleared */ fresh: { n: number; at: number }; badge: string | null; allowed: boolean; begin: () => Promise<boolean> };
/** Follows the person while `watch` is true and they have switched their map on. The phone is only asked when it may be. */
export function useMist(watch: boolean): Mist {
  const on = useSwitch('exploreFog'), days = useMost('mistDays', 0), most = useMost('mistSquares', 20000), [k, put, ready] = useKept<Kept>('mist', NO_MAP, readKept);
  const [me, setMe] = useState<At | null>(null), [fresh, setFresh] = useState({ n: 0, at: 0 }), [badge, setBadge] = useState<string | null>(null), [allowed, setAllowed] = useState(false); const now = useRef(k), before = useRef<Fix | null>(null), named = useRef<{ lat: number; lon: number } | null>(null); now.current = k;
  const save = useCallback((next: Kept) => { const r = earned(next, Math.floor(Date.now() / 86_400_000)); now.current = r.kept; put(r.kept); if (r.fresh.length) { setBadge(r.fresh[r.fresh.length - 1]); buzz(); } }, [put]);
  const take = useCallback(async (L: any, c: any, live: () => boolean) => {
    const f: Fix = { lat: c?.coords?.latitude, lon: c?.coords?.longitude, ms: c?.timestamp ?? Date.now(), off: c?.coords?.accuracy }; if (!live() || !Number.isFinite(f.lat)) return; setMe({ lat: f.lat, lng: f.lon });
    const r = add(now.current.seen, f, before.current); before.current = f; if (r.seen !== now.current.seen) save({ ...now.current, seen: keep(r.seen, days, most, f.ms) }); if (r.fresh.length) setFresh({ n: r.fresh.length, at: Date.now() });
    // the name of the state and the district comes from the phone's own maps, at most once for every eight kilometres
    if (Platform.OS === 'web' || (f.off ?? 0) > 1500 || (named.current && km(named.current, f) < 8)) return; named.current = f;
    const a = (await L.reverseGeocodeAsync({ latitude: f.lat, longitude: f.lon }).catch(() => null))?.[0]; if (!a || !live()) return; const p = visit(now.current.places, a.region, a.subregion ?? a.district ?? a.city, Math.floor(f.ms / 86_400_000)); if (p !== now.current.places) save({ ...now.current, places: p });
  }, [save, days, most]);
  useEffect(() => { if (!on || !watch || !ready || !k.on) return; let live = true, sub: any = null; const L = place(); if (!L) return; void (async () => { try {
    const p = await L.getForegroundPermissionsAsync(); if (!live) return; setAllowed(!!p.granted); if (!p.granted) return;
    const got = (c: any) => void take(L, c, () => live); if (Platform.OS === 'web') { got(await L.getCurrentPositionAsync({ accuracy: L.Accuracy.Balanced })); return; }
    sub = await L.watchPositionAsync({ accuracy: L.Accuracy.Balanced, distanceInterval: 250, timeInterval: 12_000 }, got); if (!live) sub.remove(); } catch { /* no fix here: the map stays as it is */ } })(); return () => { live = false; before.current = null; sub?.remove?.(); }; }, [on, watch, ready, k.on, take, allowed]);
  const begin = useCallback(async () => { const L = place(); if (!L) return false; const p = await askPlace(L).catch(() => null); setAllowed(!!p?.granted); put(w => ({ ...w, on: true })); return !!p?.granted; }, [put]);
  return { ready, k, put, me, fresh, badge, allowed, begin };
}

const soft = (a: number, b: number) => { const x = Math.sin(a * 127.1 + b * 311.7) * 43758.5453; return x - Math.floor(x); };
/** The mist over a map of this size. The clouds in it belong to the ground: they move with the map. */
export function MistLayer({ seen, mid, z, w, h, me, pulse }: { seen: Seen; mid: At; z: number; w: number; h: number; me?: At | null; pulse?: number }) {
  const id = `m${useId().replace(/[^a-zA-Z0-9]/g, '')}`, dark = isDark(), boxes = useMemo(() => (w > 0 ? clear(seen, viewOf(mid, z, w, h), w, h) : []), [seen, mid.lat, mid.lng, z, w, h]), calm = useReduceMotion(), ring = useRef(new Animated.Value(1)).current;
  useEffect(() => { if (!pulse || calm) return; ring.setValue(0); const a = Animated.timing(ring, { toValue: 1, duration: DUR.long, easing: EASE.out, useNativeDriver: true }); a.start(); return () => a.stop(); }, [pulse]);
  const clouds = useMemo(() => { if (!w) return []; const c = world(mid, z), g = 170, out: { x: number; y: number; rx: number; ry: number; o: number }[] = []; for (let i = Math.floor((c.x - w / 2) / g) - 1; i <= (c.x + w / 2) / g; i++) for (let j = Math.floor((c.y - h / 2) / g) - 1; j <= (c.y + h / 2) / g; j++) { const a = soft(i, j), b = soft(j + 7, i - 3); out.push({ x: (i + a) * g - c.x + w / 2, y: (j + b) * g - c.y + h / 2, rx: 70 + a * 70, ry: 22 + b * 26, o: 0.25 + a * 0.35 }); } return out; }, [mid.lat, mid.lng, z, w, h]);
  if (!w) return null; const p = me ? pinAt(me, mid, z, w, h) : null;
  return <View pointerEvents="none" style={[abs, { width: w, height: h }]}><Svg width={w} height={h} accessible={false}>
    <Defs><LinearGradient id={`${id}g`} x1="0" y1="0" x2="0" y2="1"><Stop offset="0" stopColor={dark ? '#2E2760' : '#EDE7FF'} /><Stop offset="1" stopColor={dark ? '#17122F' : '#C9BBF6'} /></LinearGradient><RadialGradient id={`${id}c`} cx="50%" cy="50%" r="50%"><Stop offset="0" stopColor={dark ? '#6A5BC0' : '#FFFFFF'} stopOpacity={0.9} /><Stop offset="1" stopColor={dark ? '#6A5BC0' : '#FFFFFF'} stopOpacity={0} /></RadialGradient>
      <Mask id={id} x="0" y="0" width={w} height={h} maskUnits="userSpaceOnUse"><Rect width={w} height={h} fill="#fff" />{boxes.map((b, i) => <Rect key={`a${i}`} x={b.x - 9} y={b.y - 9} width={b.w + 18} height={b.h + 18} rx={16} fill="#8a8a8a" />)}{boxes.map((b, i) => <Rect key={`b${i}`} x={b.x - 1.5} y={b.y - 1.5} width={b.w + 3} height={b.h + 3} rx={9} fill="#000" />)}</Mask></Defs>
    <G mask={`url(#${id})`}><Rect width={w} height={h} fill={`url(#${id}g)`} opacity={0.93} />{clouds.map((c, i) => <Ellipse key={i} cx={c.x} cy={c.y} rx={c.rx} ry={c.ry} fill={`url(#${id}c)`} opacity={c.o} />)}</G></Svg>
    {p ? <><Animated.View style={{ position: 'absolute', left: p.left - 60, top: p.top - 60, width: 120, height: 120, borderRadius: 60, borderWidth: 3, borderColor: C.violet, opacity: ring.interpolate({ inputRange: [0, 0.2, 1], outputRange: [0, 0.9, 0] }), transform: [{ scale: ring.interpolate({ inputRange: [0, 1], outputRange: [0.1, 1] }) }] }} /><View style={{ position: 'absolute', left: p.left - 10, top: p.top - 10, width: 20, height: 20, borderRadius: 10, backgroundColor: C.violet, borderWidth: 3, borderColor: '#fff' }} /></> : null}</View>;
}

const FACE: Record<string, IconName> = { first: 'flag', near: 'pin', town: 'home', rider: 'motion', rover: 'compass', far100: 'bolt', far500: 'bolt', far1500: 'bolt', d5: 'bookmark', d25: 'bookmark', d100: 'bookmark', s2: 'globe', s5: 'globe', s12: 'globe', s36: 'trophy' };
const INK: Record<string, [string, string]> = { cells: ['#8B6CFF', '#5B34E6'], far: ['#FFB84D', '#F0760A'], districts: ['#3BD0A0', '#0B8F6B'], states: ['#FF7FA6', '#D9316B'] };
const badgeName = (id: string): string => ({ first: $t(K + 'b_first', 'First step'), near: $t(K + 'b_near', 'Round the corner'), town: $t(K + 'b_town', 'Town walker'), rider: $t(K + 'b_rider', 'Rider'), rover: $t(K + 'b_rover', 'Rover'), far100: $t(K + 'b_far100', '100 km wide'), far500: $t(K + 'b_far500', '500 km wide'), far1500: $t(K + 'b_far1500', '1,500 km wide'), d5: $t(K + 'b_d5', '5 districts'), d25: $t(K + 'b_d25', '25 districts'), d100: $t(K + 'b_d100', '100 districts'), s2: $t(K + 'b_s2', '2 states'), s5: $t(K + 'b_s5', '5 states'), s12: $t(K + 'b_s12', '12 states'), s36: $t(K + 'b_s36', 'All of India') } as Record<string, string>)[id] ?? id;
const badgeHow = (what: string, n: number): string => ({ cells: $t(K + 'h_cells', '{n} squares cleared'), far: $t(K + 'h_far', 'Two places {n} km apart'), districts: $t(K + 'h_districts', '{n} districts visited'), states: $t(K + 'h_states', '{n} states and territories visited') } as Record<string, string>)[what].replace('{n}', num(n));
function Medal({ id, what, got, size = 58 }: { id: string; what: string; got: boolean; size?: number }) {
  const g = `md${id}`, [a, b] = got ? INK[what] : [C.line, C.track]; return <View accessible={false} style={{ width: size, height: size, alignItems: 'center', justifyContent: 'center' }}><Svg width={size} height={size} viewBox="0 0 60 60" style={abs}><Defs><LinearGradient id={g} x1="0" y1="0" x2="1" y2="1"><Stop offset="0" stopColor={a} /><Stop offset="1" stopColor={b} /></LinearGradient></Defs><Path d="M30 2 L52 14 Q56 16.4 56 21 L56 39 Q56 43.6 52 46 L30 58 L8 46 Q4 43.6 4 39 L4 21 Q4 16.4 8 14 Z" fill={`url(#${g})`} /><Path d="M30 8 L49 18.4 L49 41.6 L30 52 L11 41.6 L11 18.4 Z" fill="none" stroke="#fff" strokeOpacity={got ? 0.55 : 0.25} strokeWidth={1.6} /></Svg><Icon name={FACE[id] ?? 'star'} size={size * 0.38} color={got ? '#fff' : C.inkSoft} /></View>;
}

/** The whole page: the map, what has been seen, the badges, and a picture for others when the admin allows it. */
export function MistMap({ navigation, route }: any) {
  const side: Side = route?.params?.side === 'hush' ? 'hush' : 'glow', city = useTravelOn('travelMap', side), withBadges = useChoice('mistBadges', true), withPicture = useChoice('mistPicture', false), m = useMist(true), { run, busy, toast, show } = useDo(), { width } = useWindowDimensions();
  const [w, setW] = useState(0), H = Math.round(Math.min(460, Math.max(320, width * 1.05))), [mid, setMid] = useState<At>(INDIA), [z, setZ] = useState(4), [ground, setGround] = useState<MapInfo['tiles']>(null); const now = useRef({ mid, z }), from = useRef(mid), first = useRef(true), pic = useRef<any>(null); now.current = { mid, z };
  useEffect(() => { if (!city) return; let live = true; call<MapInfo>('GET', `/travel/map?side=${side}`).then(i => live && setGround(i.tiles)).catch(() => { /* the mist lies on a plain ground then */ }); return () => { live = false; }; }, [city, side]);
  useEffect(() => { if (m.me && first.current) { first.current = false; setMid(m.me); setZ(12); } }, [m.me]);
  const drag = useMemo(() => PanResponder.create({ onMoveShouldSetPanResponder: (_, g) => Math.abs(g.dx) + Math.abs(g.dy) > 6, onPanResponderTerminationRequest: () => false, onPanResponderGrant: () => { from.current = now.current.mid; }, onPanResponderMove: (_, g) => setMid(pan(from.current, now.current.z, g.dx, g.dy)) }), []);
  const sums = useMemo(() => sumsOf(m.k.seen, m.k.places), [m.k.seen, m.k.places]), list = useMemo(() => badges(sums).map(b => ({ ...b, got: b.got || m.k.got[b.id] !== undefined })), [sums, m.k.got]), won = list.filter(b => b.got).length, next = list.filter(b => !b.got).sort((a, b) => b.have / b.at - a.have / a.at)[0];
  const start = async () => { if (!(await m.begin())) show($t(K + 'no_place', 'The place of this phone is off for LoopVib. Switch it on in the phone settings, then open this page again.'), 'err'); };
  const wipe = async () => { if (await confirm({ title: $t(K + 'wipe_t', 'Forget the whole map?'), message: $t(K + 'wipe_m', 'All squares, places and badges on this phone go. This can’t be undone.'), ok: $t(K + 'wipe_ok', 'Forget it'), destructive: true })) { m.put(NO_MAP); setMid(INDIA); setZ(4); first.current = true; } };
  const save = () => run(async () => { const b = await new Promise<string>((ok, no) => { const bad = () => no(new Error($t(K + 'no_pic', 'The picture could not be made here.'))); if (!pic.current?.toDataURL) return bad(); const t = setTimeout(bad, 10_000); pic.current.toDataURL((x: string) => { clearTimeout(t); x ? ok(x.replace(/^data:image\/png;base64,/, '').replace(/\s/g, '')) : bad(); }, { width: 1080, height: 1080 }); }); if (await savePng(b, 'my-map')) show($t(K + 'saved', 'Picture saved')); });
  const stat = (n: string, words: string) => <View key={words} accessible accessibilityLabel={`${n} ${words}`} style={{ flexGrow: 1, flexBasis: 92, alignItems: 'center', paddingVertical: 10 }}><Text style={[T.h2, { fontVariant: ['tabular-nums'] }]}>{n}</Text><Text style={[T.small, { textAlign: 'center' }]}>{words}</Text></View>;
  const round = (name: IconName | 'less', label: string, f: () => void) => <Pressable key={label} accessibilityRole="button" accessibilityLabel={label} onPress={f} style={{ width: 44, height: 44, borderRadius: 22, alignItems: 'center', justifyContent: 'center', backgroundColor: C.surface, borderWidth: 1, borderColor: C.line }}>{name === 'less' ? <View style={{ width: 14, height: 2.4, borderRadius: 1, backgroundColor: C.ink }} /> : <Icon name={name} size={19} color={C.ink} />}</Pressable>;
  return <Page title={$t(K + 'title', 'My map in the mist')} sub={$t(K + 'sub', 'India clears where you have been')} toast={toast}>
    <View onLayout={e => setW(Math.round(e.nativeEvent.layout.width))} {...drag.panHandlers} accessible={false} style={{ height: H, borderRadius: 26, overflow: 'hidden', backgroundColor: isDark() ? '#1B2B25' : '#DDEFD9' }}>
      {ground && w ? tilesFor(mid, z, w, H).map(t => <Image key={`${t.z}/${t.x}/${t.y}`} source={{ uri: tileUrl(ground.url, t) }} accessible={false} style={{ position: 'absolute', left: t.left, top: t.top, width: TILE + 0.5, height: TILE + 0.5 }} />) : null}
      <MistLayer seen={m.k.seen} mid={mid} z={z} w={w} h={H} me={m.me} pulse={m.fresh.at} />
      <View pointerEvents="box-none" style={{ position: 'absolute', right: 12, top: 12, gap: 8 }}>{round('plus', $t(K + 'in', 'Zoom in'), () => setZ(zoomBy(z, 1)))}{round('less', $t(K + 'out', 'Zoom out'), () => setZ(zoomBy(z, -1)))}{m.me ? round('pin', $t(K + 'to_me', 'Go to my place'), () => { setMid(m.me!); setZ(Math.max(z, 12)); }) : null}{round('globe', $t(K + 'all', 'All of India'), () => { setMid(INDIA); setZ(4); })}</View>
      <View accessibilityLiveRegion="polite" style={{ position: 'absolute', left: 12, top: 12, backgroundColor: C.surface, borderRadius: 18, paddingHorizontal: 13, paddingVertical: 8 }}><Text style={{ color: C.ink, fontWeight: '800', fontSize: vfs(13) }}>{Date.now() - m.fresh.at < 6000 && m.fresh.n ? (m.fresh.n === 1 ? $t(K + 'new1', 'A new square!') : $t(K + 'newn', '{n} new squares!').replace('{n}', num(m.fresh.n))) : $t(K + 'km2', '{n} km² clear').replace('{n}', num(Math.round(sums.km2)))}</Text></View>
      {ground?.credit ? <Text pointerEvents="none" style={{ position: 'absolute', left: 8, bottom: 5, fontSize: vfs(10), color: C.ink, backgroundColor: C.surface + 'CC', paddingHorizontal: 4, borderRadius: 4 }}>{ground.credit}</Text> : null}</View>
    {!m.ready ? null : !m.k.on ? <Card style={{ gap: S.sm }}><Head>{$t(K + 'begin_t', 'Clear your own India')}</Head><Text style={T.body}>{$t(K + 'begin_w', 'While this map or the city map is open, the square you stand in clears, about two kilometres wide. Take it along on a ride, a walk or a trip.')}</Text><Text style={T.body}>{$t(K + 'begin_p', 'The squares stay on this phone. We never get them, and nothing is noted while the map is closed.')}</Text><Btn icon="compass" title={$t(K + 'begin', 'Start my map')} onPress={() => void start()} /></Card>
      : !m.allowed && Platform.OS !== 'web' ? <Card style={{ gap: S.sm }}><Text style={T.body}>{$t(K + 'off_place', 'The place of this phone is off for LoopVib, so no new squares clear.')}</Text><Btn small icon="pin" title={$t(K + 'allow', 'Allow my place')} onPress={() => void start()} /></Card> : null}
    <Card><View style={{ flexDirection: 'row', flexWrap: 'wrap' }}>{stat(num(sums.cells), $t(K + 's_cells', 'squares'))}{stat(num(sums.districts), $t(K + 's_districts', 'districts'))}{stat(num(sums.states), $t(K + 's_states', 'of 36 states and territories'))}{stat(num(Math.round(sums.far)), $t(K + 's_far', 'km between the farthest two'))}</View></Card>
    {withBadges ? <Card style={{ gap: S.md }}><Head>{$t(K + 'badges', '{a} of {b} badges').replace('{a}', String(won)).replace('{b}', String(list.length))}</Head>
      {m.badge ? <View accessibilityLiveRegion="polite" style={{ flexDirection: 'row', alignItems: 'center', gap: S.md }}><Medal id={m.badge} what={list.find(b => b.id === m.badge)?.what ?? 'cells'} got /><Text style={[T.h3, { flex: 1 }]}>{$t(K + 'won', 'New badge: {n}').replace('{n}', badgeName(m.badge))}</Text></View> : next ? <View style={{ gap: 6 }}><Text style={T.small}>{$t(K + 'next', 'Next: {n}').replace('{n}', `${badgeName(next.id)}. ${badgeHow(next.what, next.at)}`)}</Text><Bar pct={Math.round(next.have / next.at * 100)} /></View> : null}
      <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: S.sm }}>{list.map(b => <View key={b.id} accessible accessibilityLabel={`${badgeName(b.id)}. ${badgeHow(b.what, b.at)}. ${b.got ? $t(K + 'have', 'You have it') : `${num(b.have)} / ${num(b.at)}`}`} style={{ width: 96, alignItems: 'center', gap: 4, paddingVertical: 6 }}><Medal id={b.id} what={b.what} got={b.got} /><Text numberOfLines={2} style={[T.small, { textAlign: 'center', color: b.got ? C.ink : C.inkSoft, fontWeight: b.got ? '700' : '500' }]}>{badgeName(b.id)}</Text>{b.got ? null : <Text style={[T.small, { fontVariant: ['tabular-nums'] }]}>{num(b.have)} / {num(b.at)}</Text>}</View>)}</View></Card> : null}
    {withPicture && sums.cells ? <Card style={{ gap: S.sm }}><Head>{$t(K + 'pic_t', 'A picture for others')}</Head><View style={{ alignItems: 'center' }}><Poster svg={pic} seen={m.k.seen} lines={[`${num(sums.states)} ${$t(K + 'p_states', 'states and territories')}`, `${num(sums.districts)} ${$t(K + 's_districts', 'districts')}`]} size={Math.min(300, Math.max(200, w - 40))} /></View><Note>{$t(K + 'pic_w', 'It shows areas of about 17 km, never a street or your home. It is only saved on this phone; you decide who gets it.')}</Note><Btn small kind="ghost" icon="download" disabled={busy} title={$t(K + 'pic_save', 'Save the picture')} onPress={save} /></Card> : null}
    {m.ready && m.k.on ? <Card style={{ gap: S.sm }}><ToggleRow value={m.k.on} onChange={v => m.put(x => ({ ...x, on: v }))} label={$t(K + 'keep_on', 'Clear squares while the map is open')} /><View style={wrap}>{city ? <Btn small kind="ghost" icon="pin" title={$t(K + 'city', 'City map')} onPress={() => navigation.navigate('CityMap', { side })} /> : null}<Btn small kind="ghost" icon="trash" title={$t(K + 'wipe', 'Forget my map')} onPress={() => void wipe()} /></View><Note>{$t(K + 'names', 'The names of states and districts come from the maps of your phone.')}</Note></Card> : null}
  </Page>;
}

/** The picture for others: India from far away as clearings in the mist, no smaller than about 17 km. */
function Poster({ svg, seen, lines, size }: { svg: React.Ref<any>; seen: Seen; lines: string[]; size: number }) {
  const boxes = useMemo(() => clear(seen, INDIA_VIEW, 1000, 1000 * 1.13, 9, 8), [seen]);
  return <Svg ref={svg} width={size} height={size} viewBox="0 0 1080 1080" accessibilityLabel={$t(K + 'pic_t', 'A picture for others')}><Defs><LinearGradient id="pg" x1="0" y1="0" x2="0.4" y2="1"><Stop offset="0" stopColor="#3B2A8C" /><Stop offset="1" stopColor="#120C2E" /></LinearGradient><RadialGradient id="pl" cx="50%" cy="50%" r="50%"><Stop offset="0" stopColor="#FFF3C4" /><Stop offset="1" stopColor="#FFB648" /></RadialGradient></Defs><Rect width={1080} height={1080} fill="url(#pg)" />
    {Array.from({ length: 22 }, (_, i) => <Ellipse key={i} cx={soft(i, 1) * 1080} cy={soft(i, 2) * 1080} rx={120 + soft(i, 3) * 160} ry={34 + soft(i, 4) * 40} fill="#8E7BEA" opacity={0.08 + soft(i, 5) * 0.1} />)}
    <G transform="translate(150 60) scale(0.78)">{boxes.map((b, i) => <Rect key={`h${i}`} x={b.x - 12} y={b.y - 12} width={b.w + 24} height={b.h + 24} rx={18} fill="#FFD27A" opacity={0.22} />)}{boxes.map((b, i) => <Rect key={i} x={b.x} y={b.y} width={Math.max(8, b.w)} height={Math.max(8, b.h)} rx={5} fill="url(#pl)" />)}</G>
    <SvgText x={60} y={960} fill="#fff" fontSize={54} fontWeight="800">{lines[0]}</SvgText><SvgText x={60} y={1022} fill="#D9CFFF" fontSize={40} fontWeight="600">{lines[1]}</SvgText><Circle cx={1000} cy={1000} r={26} fill="none" stroke="#FFD27A" strokeWidth={8} /><Circle cx={1000} cy={1000} r={9} fill="#FFD27A" /></Svg>;
}
