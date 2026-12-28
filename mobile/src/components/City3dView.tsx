import { inkOn } from '../lib/contrast';
import { useSwitch } from '../lib/config';
// The 3D city inside VibeMap (screens/CityMap) and inside the map video maker (components/MapVideo). Server switch travelCity3d, OFF.
// Drawn on this phone from our own cut of the open map. Old phones, a low battery (the person's choice) and a phone that can't draw it get the flat map.
import { vfs, vsp } from '../theme/tokens';
import React, { useEffect, useMemo, useRef, useState } from 'react';
import { PanResponder, Platform, Pressable, ScrollView, Text, View } from 'react-native';
import { GLView } from 'expo-gl';
import { C, R, S, T } from '../theme/tokens';
import { Btn, Card, Chip, ToggleRow } from './UI';
import { Icon } from './Icon';
import { call } from '../lib/api';
import { t as $t, useConfig } from '../lib/config';
import { isLowEnd } from '../lib/deviceClass';
import { lowBatteryNow } from '../lib/lowBattery';
import { useReduceMotion } from '../lib/motion';
import { MAP_LICENCE, type At } from '../lib/cityMap';
import { openLinkSafely } from '../lib/linkSafety';
import { linkKey } from '../lib/linkKey';
import type { TravelItem } from '../lib/travel';
import { BROWSER, CAM0, Cam, City, City3dData, Light, LIGHTS, LookPrefs, PHONE, build, built, degrees, dragCam, metres, nearer, nearestRun, onScreen } from '../lib/city3d';
import { Art, Pick3d, Stage, shadowSize } from '../lib/city3dGl';
import { Kept3d, canKeep, covers, drop3d, keep3d, kept3d, read3d, saveLook } from '../lib/city3dKeep';

export const lightName = (l: Light) => (l === 'morning' ? $t('app.components.City3dView.morning', 'Morning') : l === 'evening' ? $t('app.components.City3dView.evening', 'Evening') : $t('app.components.City3dView.night', 'Night'));
/** Why this phone keeps the flat map, or null. */
export function useFlatWhy(look: LookPrefs | null): 'old' | 'battery' | null { const low = useConfig(x => lowBatteryNow(x.cfg)); return isLowEnd() ? 'old' : look?.flatLow && low ? 'battery' : null; }

export type Town = { city: City | null; at: At; data: City3dData | null; part: number; err: string | null; kept: boolean };
/** Loads the 3D place round `at` and builds it; moving further than 600 m loads the next one. */
export function useCity3d(side: string, at: At, look: LookPrefs | null, on = true): Town { const [s, setS] = useState<Town>({ city: null, at, data: null, part: 0, err: null, kept: false }); const cur = useRef<At | null>(null); const lk = look ? `${look.buildings}${look.trees}` : '';
  const far = !cur.current || Math.hypot(...metres(cur.current, at)) > 600; const want = far ? at : cur.current!; const key = on && look ? `${want.lat.toFixed(5)},${want.lng.toFixed(5)}|${lk}` : '';
  useEffect(() => { if (!key || !look) return; let live = true; cur.current = want; const here = want; setS(x => ({ ...x, part: 0.02, err: null }));
    (async () => { let data: City3dData, mid = here, kept = false;
      try { data = await call<City3dData>('GET', `/travel/map/city3d?side=${side}&lat=${here.lat.toFixed(5)}&lng=${here.lng.toFixed(5)}`, undefined, 30000); }
      catch (e: any) { const k = e?.status == null ? await read3d(here) : null; if (!k) throw e; data = k.data; mid = k.at; kept = true; }
      if (!live) return; const o = Platform.OS === 'web' ? BROWSER : PHONE; const city = await built(build(data, mid, { ...o, buildings: look.buildings, trees: look.trees ? o.trees : 0 }), () => !live, p => { if (live) setS(x => (p - x.part > 0.08 ? { ...x, part: p } : x)); });
      if (live && city) setS({ city, at: mid, data, part: 1, err: null, kept }); })().catch((e: any) => { if (live) setS(x => ({ ...x, city: null, part: 0, err: e?.message ?? 'The 3D map could not open' })); });
    return () => { live = false; }; }, [key]);
  return s; }

type Eye = { cam: Cam; light: Light; pick?: Pick3d };
/** Only the picture. `eye(sec)` gives the camera for each moment while `play` is on; else `still` is drawn when it changes. */
/** `art` and `stamp`: the places of the 3D story (components/Story3D) on the same picture surface; another stamp = another place. */
export function CityPicture({ art, stamp, city, still, eye, play, moving, height, onView, onFail, handlers, children, real = false }: { art?: (gl: any) => Promise<Art>; stamp?: string; /** owner 29 Dec: the photoreal look (features.photorealStyle) */ real?: boolean; city: City; still: Eye; eye?: (sec: number) => Eye; play: boolean; moving: boolean; height: number; onView?: (m: Float32Array, w: number, h: number) => void; onFail: () => void; handlers?: any; children?: React.ReactNode }) {
  const st = useRef<Stage | null>(null), gl = useRef<any>(null), box = useRef({ w: 0, h: height }); const now = useRef(still); now.current = still; const ey = useRef(eye); ey.current = eye; const rl = useRef(real); rl.current = real; const bad = useRef(false); const t0 = useRef(Date.now());
  const paint = () => { const s = st.current, g = gl.current; if (!s || bad.current) return; try { const sec = (Date.now() - t0.current) / 1000, e = ey.current?.(sec) ?? now.current; const m = s.draw(e.cam, e.light, sec, g.drawingBufferWidth, g.drawingBufferHeight, e.pick ?? null, null, rl.current); onView?.(m, box.current.w, box.current.h); } catch { bad.current = true; onFail(); } };
  const run = play || moving; const ok = async (g: any) => { try { const a = art ? await art(g) : null; gl.current = g; bad.current = false; st.current = new Stage(g, city, moving, shadowSize(), a); } catch { bad.current = true; onFail(); return; } paint(); };
  useEffect(() => { if (!run) return; t0.current = Date.now(); let live = true, last = 0; const step = (t: number) => { if (!live) return; if (t - last > 30) { last = t; paint(); } requestAnimationFrame(step); }; requestAnimationFrame(step); return () => { live = false; }; }, [run]);
  useEffect(() => { if (!run) paint(); }, [still, run, real]);
  return <View {...handlers} onLayout={e => { box.current = { w: e.nativeEvent.layout.width, h: e.nativeEvent.layout.height }; setTimeout(paint, 60); }} accessibilityLabel={$t('app.components.City3dView.picture', '3D map picture')}
    style={{ height, borderRadius: R.md, overflow: 'hidden', backgroundColor: C.violet + '14', borderWidth: 1, borderColor: C.line }}>
    <GLView key={stamp ?? `${city.count}-${city.trees}-${moving}`} pointerEvents="none" style={{ flex: 1 }} onContextCreate={ok} />{children}</View>; }

export function Waiting({ part, height, err, onFlat }: { part: number; height: number; err: string | null; onFlat?: () => void }) { return <View style={{ height, borderRadius: R.md, backgroundColor: C.violet + '14', borderWidth: 1, borderColor: C.line, alignItems: 'center', justifyContent: 'center', padding: S.lg }}>
  {err ? <><Text style={[T.body, { textAlign: 'center' }]}>{err}</Text>{onFlat ? <Btn small kind="ghost" style={{ marginTop: S.md }} title={$t('app.components.City3dView.use_flat', 'Use the flat map')} onPress={onFlat} /> : null}</>
    : <><Text style={T.small} accessibilityLiveRegion="polite">{$t('app.components.City3dView.building', 'Drawing the city on your phone…')}</Text><View style={{ width: 160, height: 6, borderRadius: 3, backgroundColor: C.line, marginTop: 8, overflow: 'hidden' }}><View style={{ height: 6, width: `${Math.round(part * 100)}%`, backgroundColor: C.violet }} /></View></>}</View>; }

/** The 3D map as a page part: drag to move or turn, + and -, metro and roads, light, places, and the person's own choices. */
export function City3dView({ side, at, look, setLook, name, moving, height, places, onPlace, onMove, onFlat, onVideo, mapName }: { side: string; at: At; look: LookPrefs; setLook: (p: LookPrefs) => void; name: string; moving: boolean; height: number; places: TravelItem[]; onPlace: (p: TravelItem) => void; onMove: (a: At) => void; onFlat: () => void; onVideo?: (a: At) => void; mapName: string }) {
  const town = useCity3d(side, at, look); const [cam, setCam] = useState<Cam>(CAM0); const [light, setLight] = useState<Light>('morning'); const [pick, setPick] = useState<Pick3d>(null); const [turning, setTurning] = useState(false); const [dead, setDead] = useState(false); const [note, setNote] = useState(''); const [mine, setMine] = useState(false); const [credit, setCredit] = useState(true);
  const [pins, setPins] = useState<{ p: TravelItem; left: number; top: number }[]>([]); const [kept, setKept] = useState<Kept3d[]>([]); useEffect(() => { if (canKeep) kept3d().then(setKept); }, []); const held = covers(kept, town.at);
  useEffect(() => { const id = setTimeout(() => setCredit(false), 5000); return () => clearTimeout(id); }, []);
  const camR = useRef(cam); camR.current = cam; const from = useRef(cam), tr = useRef(turning); tr.current = turning; const held0 = useRef(false); const midR = useRef(town.at);
  useEffect(() => { const old = midR.current; midR.current = town.at; const d = metres(old, town.at); if (Math.hypot(...d) < 1) return; setCam(c => ({ ...c, x: c.x - d[0], y: c.y - d[1] })); }, [town.at.lat, town.at.lng]);      // the next square is loaded under the same camera
  useEffect(() => { const d = metres(town.at, at); if (Math.hypot(d[0] - camR.current.x, d[1] - camR.current.y) > 30) setCam(c => ({ ...c, x: d[0], y: d[1] })); }, [at.lat, at.lng]);      // a place was picked elsewhere on the page
  const rest = () => { held0.current = false; onMove(degrees(midR.current, [camR.current.x, camR.current.y])); };
  const hands = useMemo(() => PanResponder.create({ onMoveShouldSetPanResponder: (_, g) => Math.abs(g.dx) + Math.abs(g.dy) > 6, onPanResponderTerminationRequest: () => false, onPanResponderGrant: () => { from.current = camR.current; held0.current = true; setPins([]); },
    onPanResponderMove: (_, g) => setCam(dragCam(from.current, g.dx, g.dy, height, tr.current)), onPanResponderRelease: rest, onPanResponderTerminate: rest }), []);
  /* mapFlyThrough (vl9 22 Dec, OFF): one slow circle round the middle, 20 s; any touch stops it */
  const flyOn = useSwitch('mapFlyThrough'), realOn = useSwitch('photorealStyle'); const [flying, setFlying] = useState(false);
  useEffect(() => { if (!flying) return; const t0 = Date.now(), c0 = camR.current; const id = setInterval(() => { const k = (Date.now() - t0) / 20000; if (k >= 1 || held0.current) { setFlying(false); return; } setCam({ ...c0, turn: c0.turn + k * Math.PI * 2 }); }, 50); return () => clearInterval(id); }, [flying]);
  const still = useMemo(() => ({ cam, light, pick }), [cam, light, pick]); const last = useRef(0);
  const onView = (m: Float32Array, w: number, h: number) => { const t = Date.now(); if (held0.current || !w || t - last.current < 250) return; last.current = t; const out = places.map(p => { const v = metres(midR.current, p); const s = onScreen(m, [v[0], v[1], 14], w, h); return s && Math.hypot(v[0] - cam.x, v[1] - cam.y) < 700 ? { p, ...s } : null; }).filter((x): x is NonNullable<typeof x> => !!x).slice(0, 14);
    setPins(o => (o.length === out.length && o.every((x, i) => x.p.id === out[i].p.id && Math.abs(x.left - out[i].left) < 1 && Math.abs(x.top - out[i].top) < 1) ? o : out)); };
  useEffect(() => { last.current = 0; setCam(c => ({ ...c })); }, [places]);
  const nearest = (k: 'metro' | 'road') => { const e = town.city ? nearestRun(town.city.runs, k, cam.x, cam.y) : null; if (!e) { setNote(k === 'metro' ? $t('app.components.City3dView.no_metro', 'No metro line above the ground near here in the open map.') : $t('app.components.City3dView.no_road', 'No main road near here in the open map.')); return; } setNote(''); setCam(c => ({ ...c, x: e[0], y: e[1], far: Math.min(c.far, 420) })); onMove(degrees(town.at, [e[0], e[1]])); };
  const round = (on: boolean) => ({ minWidth: 44, height: 44, borderRadius: 22, paddingHorizontal: vsp(8), alignItems: 'center' as const, justifyContent: 'center' as const, backgroundColor: on ? C.violet : C.surface, borderWidth: 1, borderColor: C.line });
  const put = (p: Partial<LookPrefs>) => { const n = { ...look, ...p }; setLook(n); saveLook(n); }; const calm = useReduceMotion(), cars = moving && look.moving && !calm;      // Less motion: the cars and trains stand still
  return <View>
    {!town.city || dead ? <Waiting part={town.part} height={height} err={dead ? $t('app.components.City3dView.cant', 'This phone can’t draw the 3D map. The flat map works here.') : town.err} onFlat={onFlat} />
      : <CityPicture real={realOn} city={town.city} still={still} play={false} moving={cars} height={height} onView={onView} onFail={() => setDead(true)} handlers={hands.panHandlers}>
        {pins.map(x => <Pressable key={x.p.id} onPress={() => onPlace(x.p)} accessibilityRole="button" accessibilityLabel={x.p.name} hitSlop={8} style={{ position: 'absolute', left: x.left - 14, top: x.top - 28, width: 28, height: 28, borderRadius: 14, alignItems: 'center', justifyContent: 'center', backgroundColor: C.violet, borderWidth: 2, borderColor: '#fff' }}><Icon name="pin" size={14} color={inkOn(C.violet)} /></Pressable>)}
        <View style={{ position: 'absolute', right: 10, top: 10, gap: 8 }}>
          {([['plus', 0.75, $t('app.components.City3dView.nearer', 'Nearer')], ['minus', 1.33, $t('app.components.City3dView.further', 'Further away')]] as const).map(([n, k, l]) => <Pressable key={n} accessibilityRole="button" accessibilityLabel={l} onPress={() => setCam(c => nearer(c, k))} style={round(false)}>{n === 'plus' ? <Icon name="plus" size={20} color={C.ink} /> : <View style={{ width: 14, height: 2, borderRadius: 1, backgroundColor: C.ink }} />}</Pressable>)}
          {flyOn ? <Pressable accessibilityRole="button" accessibilityLabel={$t('app.components.City3dView.fly', 'Fly around')} accessibilityState={{ selected: flying }} onPress={() => setFlying(!flying)} style={round(flying)}><Text style={{ fontWeight: '800', color: flying ? '#fff' : C.ink }}>{$t('app.components.City3dView.fly_short', 'Fly')}</Text></Pressable> : null}
          <Pressable accessibilityRole="button" accessibilityState={{ selected: turning }} onPress={() => setTurning(!turning)} style={round(turning)}><Text style={{ fontWeight: '800', fontSize: vfs(13), color: turning ? '#fff' : C.ink }}>{$t('app.components.City3dView.turn', 'Turn')}</Text></Pressable>
          <Pressable accessibilityRole="button" onPress={onFlat} style={round(false)}><Text style={{ fontWeight: '800', fontSize: vfs(13), color: C.ink }}>{$t('app.components.City3dView.flat', 'Flat')}</Text></Pressable></View>
        <View pointerEvents="box-none" style={{ position: 'absolute', left: 6, bottom: 4, right: 6, flexDirection: 'row', alignItems: 'center', gap: 6 }}>
          <Text maxFontSizeMultiplier={1.3} style={{ flexShrink: 1, fontSize: vfs(12), fontWeight: '700', color: C.ink, backgroundColor: C.surface + 'E6', paddingHorizontal: vsp(6), paddingVertical: vsp(2), borderRadius: 6, overflow: 'hidden' }}>{mapName}</Text>
          <Pressable onPress={() => setCredit(!credit)} accessibilityRole="button" accessibilityLabel={$t('app.components.City3dView.credit', 'Map data credit')} accessibilityState={{ expanded: credit }} hitSlop={12} style={{ width: 22, height: 22, borderRadius: 11, alignItems: 'center', justifyContent: 'center', backgroundColor: C.surface + 'E6', borderWidth: 1, borderColor: C.line }}><Text style={{ fontSize: vfs(12), fontWeight: '700', color: C.ink }}>i</Text></Pressable>
          {credit ? <Text numberOfLines={3} accessibilityRole="link" onPress={() => openLinkSafely(MAP_LICENCE)} {...linkKey(() => openLinkSafely(MAP_LICENCE))} style={{ flexShrink: 1, fontSize: vfs(10), color: C.ink, backgroundColor: C.surface + 'E6', paddingHorizontal: vsp(4), paddingVertical: vsp(2), borderRadius: 4, overflow: 'hidden' }}>{`${town.data?.credit ?? ''}. ${$t('app.components.City3dView.honest', 'Heights the map doesn’t give are guessed. Trees, cars and trains are for looks, not live.')}`}</Text> : null}</View>
        {town.kept ? <Text style={{ position: 'absolute', left: 10, top: 10, fontSize: vfs(12), fontWeight: '700', color: C.ink, backgroundColor: C.surface, paddingHorizontal: vsp(10), paddingVertical: vsp(5), borderRadius: 14, overflow: 'hidden' }}>{$t('app.components.City3dView.offline', 'Offline')}</Text> : null}
      </CityPicture>}
    <ScrollView horizontal showsHorizontalScrollIndicator={false} contentContainerStyle={{ gap: 8, paddingRight: vsp(8) }} style={{ marginTop: S.sm }}>
      <Chip label={$t('app.components.City3dView.metro', 'Metro')} icon="layers" active={pick === 'metro'} onPress={() => { setNote(''); setPick(pick === 'metro' ? null : 'metro'); }} /><Chip label={$t('app.components.City3dView.roads', 'Roads')} icon="flag" active={pick === 'road'} onPress={() => { setNote(''); setPick(pick === 'road' ? null : 'road'); }} />
      {LIGHTS.map(l => <Chip key={l} label={lightName(l)} active={light === l} onPress={() => setLight(l)} />)}<Chip label={$t('app.components.City3dView.mine', 'My choices')} icon="gear" active={mine} onPress={() => setMine(!mine)} /></ScrollView>
    {pick ? <View style={{ flexDirection: 'row', alignItems: 'center', flexWrap: 'wrap', gap: 8, marginTop: S.sm }}><Text style={[T.small, { flex: 1, minWidth: 180 }]}>{pick === 'metro' ? $t('app.components.City3dView.metro_note', 'Metro lines from the open map. Trains shown are not live.') : $t('app.components.City3dView.road_note', 'Main roads from the open map. Cars shown are not live traffic.')}</Text>
      <Btn small kind="ghost" title={pick === 'metro' ? $t('app.components.City3dView.near_metro', 'Nearest metro line') : $t('app.components.City3dView.near_road', 'Nearest main road')} onPress={() => nearest(pick)} /></View> : null}
    {note ? <Text style={[T.small, { marginTop: 6 }]} accessibilityLiveRegion="polite">{note}</Text> : null}
    {onVideo && town.city && !dead ? <Btn small kind="ink" icon="play" style={{ alignSelf: 'flex-start', marginTop: S.sm }} title={$t('app.components.City3dView.video', 'Make a map video')} onPress={() => onVideo(degrees(town.at, [cam.x, cam.y]))} /> : null}
    {mine ? <Card style={{ marginTop: S.md }}><Text style={T.h3}>{$t('app.components.City3dView.how', 'How the 3D map looks')}</Text>
      <ToggleRow label={$t('app.components.City3dView.p_build', '3D buildings')} value={look.buildings} onChange={v => put({ buildings: v })} />
      {moving && !calm ? <ToggleRow label={$t('app.components.City3dView.p_move', 'Moving cars and trains (for looks, not live)')} value={look.moving} onChange={v => put({ moving: v })} /> : null}
      <ToggleRow label={$t('app.components.City3dView.p_tree', 'Trees')} value={look.trees} onChange={v => put({ trees: v })} />
      <ToggleRow label={$t('app.components.City3dView.p_low', 'Use the flat map on low battery')} value={look.flatLow} onChange={v => put({ flatLow: v })} />
      <Text style={[T.small, { marginTop: 6 }]}>{$t('app.components.City3dView.private', 'These choices stay on this phone. Your own place is never put on the 3D map.')}</Text>
      {canKeep && town.data ? held ? <Btn small kind="ghost" icon="trash" style={{ alignSelf: 'flex-start', marginTop: S.sm }} title={$t('app.components.City3dView.drop', 'Remove this place from my phone')} onPress={() => drop3d(held.id).then(setKept).catch(() => {})} />
        : <Btn small kind="ghost" icon="download" style={{ alignSelf: 'flex-start', marginTop: S.sm }} title={$t('app.components.City3dView.keep', 'Keep this place for no internet')} onPress={() => keep3d(town.at, name, town.data!).then(setKept).catch(() => setNote($t('app.components.City3dView.not_kept', 'Not saved. Is there space on your phone?')))} /> : null}</Card> : null}
  </View>; }
