// Turn it round (features.spinView, OFF; owner yes 26 Dec 2026): on a product's page a picture that turns with the finger, and for the store a camera that takes 8 to 36 photos while one walks round the thing. Plain photos, no 3D file.
// Server: backend/app/spin_view.py. The admin sets how many photos, how much room a store has, which stores may do it and whether staff look first.
import React, { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import { Animated, Image, PanResponder, Platform, Pressable, ScrollView, Text, View } from 'react-native';
import { initialWindowMetrics } from 'react-native-safe-area-context';
import Svg, { Circle, Ellipse, Path } from 'react-native-svg';
import * as WebCam from '../chat/webCamera';
import { ApiError, call } from '../lib/api';
import { buzz } from '../lib/comfort';
import { t as $t, useSwitch } from '../lib/config';
import { isLowEnd } from '../lib/deviceClass';
import { confirm } from '../lib/dialog';
import { pickMany } from '../lib/media';
import { mediaUri } from '../lib/mediaUri';
import { MoModal, useReduceMotion } from '../lib/motion';
import { okToUploadNow } from '../lib/netWarn';
import { picture } from '../lib/picture';
import { stayAwake } from '../lib/stayAwake';
import { fileSize, uploadResumable } from '../lib/uploads';
import { Bar, Btn, Card, Chip, Segmented, Tag, useToast } from '../components/UI';
import { Icon } from '../components/Icon';
import { MediaViewer, type ViewerSource } from '../components/MediaViewer';
import { Head, Note, wrap } from '../ideas/kit';
import { Frame, Off, Wait, failed, useLoad, useStore } from '../shop/storeKit';
import { DUR } from '../theme/motionTokens';
import { C, S, T, vfs } from '../theme/tokens';
import { useMost } from './choice';
import { forget, smallCopy, type Copy } from './smallCopy';
import { axesOf, degrees, due, eased, fault, frameAt, glide, knob, LEAST, lighter, mostOf, order, plateBeat, roundSpeed, shown, sizeFor, STOPS, TOO_FAST } from './spinRules';

const K = 'app.engines.Spin.', SIDE = 1200;
const abs = { position: 'absolute' as const, top: 0, left: 0, right: 0, bottom: 0 };

/** The picture that turns. `go`: turn to this photo (a tap on the strip of the store). */
export function TurnView({ uris: all, ratio = 1, name, hint = true, go, onRest, onLarge }: { uris: string[]; ratio?: number; name: string; hint?: boolean; go?: { i: number }; onRest?: (i: number) => void; onLarge?: (i: number) => void }) {
  const calm = useReduceMotion(), uris = useMemo(() => lighter(all, isLowEnd() && !go), [all, !go]), n = uris.length, plan = useMemo(() => order(n), [n]);
  const [w, setW] = useState(300), [many, setMany] = useState(1), [here, setHere] = useState(0), [used, setUsed] = useState(false); const f = useRef(new Animated.Value(0)).current;
  const ready = useRef(new Set<number>()), now = useRef(0), from = useRef(0), raf = useRef(0), wide = useRef(w); wide.current = w;
  useEffect(() => { ready.current = new Set(); now.current = 0; f.setValue(0); setMany(1); setHere(0); return () => cancelAnimationFrame(raf.current); }, [uris]);
  useEffect(() => { const a = Animated.timing(f, { toValue: 0, duration: DUR.tick, useNativeDriver: Platform.OS !== 'web' }); a.start(); return () => a.stop(); }, []);   // from here on the phone itself changes the pictures, without drawing the page again
  const put = useCallback((i: number) => { const k = ((i % n) + n) % n; if (k === 0 && now.current !== 0) buzz(); now.current = k; const s = shown(k, ready.current, n); if (s !== null) f.setValue(s); }, [n]);
  const rest = useCallback(() => { setHere(now.current); onRest?.(now.current); }, [onRest]);
  const run = useCallback((frames: number, ms: number, then?: () => void) => { cancelAnimationFrame(raf.current); const a = now.current, t0 = Date.now(); const step = () => { const t = ms ? Math.min(1, (Date.now() - t0) / ms) : 1; put(a + Math.round(eased(t) * frames)); if (t < 1) raf.current = requestAnimationFrame(step); else { rest(); then?.(); } }; step(); }, [put, rest]);
  const got = (i: number) => { ready.current.add(i); const c = ready.current.size; setMany(m => Math.max(m, Math.min(n, c + 3))); if (!raf.current || !used) put(now.current); if (hint && !calm && !used && c === Math.min(n, 8)) run(Math.max(2, Math.round(n / 6)), 520, () => run(-Math.max(2, Math.round(n / 6)), 620)); };
  useEffect(() => { if (go) { cancelAnimationFrame(raf.current); put(go.i); setHere(now.current); } }, [go]);
  const pan = useMemo(() => PanResponder.create({ onMoveShouldSetPanResponder: (_, g) => Math.abs(g.dx) > 6 && Math.abs(g.dx) > Math.abs(g.dy) * 1.2, onPanResponderTerminationRequest: () => false,
    onPanResponderGrant: () => { cancelAnimationFrame(raf.current); from.current = now.current; setUsed(true); }, onPanResponderMove: (_, g) => put(frameAt(from.current, g.dx, wide.current, n)),
    onPanResponderRelease: (_, g) => { const x = glide(g.vx, wide.current, n, calm); if (x.frames) run(x.frames, x.ms); else rest(); }, onPanResponderTerminate: () => rest() }), [n, calm, put, run, rest]);
  const rx = Math.min(120, w * 0.3), ry = 13, dots = useMemo(() => Array.from({ length: n }, (_, i) => knob(i, n, rx, ry)), [n, rx]), turn = (by: number) => { setUsed(true); run(by * Math.max(1, Math.round(n / 8)), calm ? 0 : 260); };
  return <View onLayout={e => setW(e.nativeEvent.layout.width)}>
    <View {...pan.panHandlers} accessible accessibilityRole="adjustable" accessibilityLabel={`${name}. ${$t(K + 'drag', 'Drag to turn it')}`} accessibilityValue={{ text: $t(K + 'deg', 'Turned by {n} degrees').replace('{n}', String(degrees(here, n))) }} accessibilityActions={[{ name: 'increment' }, { name: 'decrement' }, ...(onLarge ? [{ name: 'activate', label: $t(K + 'large', 'See this side large') }] : [])]}
      onAccessibilityAction={e => (e.nativeEvent.actionName === 'activate' ? onLarge?.(now.current) : turn(e.nativeEvent.actionName === 'increment' ? 1 : -1))} style={{ width: '100%', aspectRatio: ratio, borderRadius: 18, overflow: 'hidden', backgroundColor: C.track }}>
      {plan.slice(0, many).map(i => <Animated.View key={i} pointerEvents="none" style={[abs, { opacity: n < 2 ? 1 : f.interpolate({ inputRange: [i - 1, i, i + 1], outputRange: [0, 1, 0], extrapolate: 'clamp' }) }]}><Image source={{ uri: uris[i] }} fadeDuration={0} resizeMode="cover" style={{ width: '100%', height: '100%' }} onLoad={() => got(i)} onError={() => setMany(m => Math.min(n, m + 1))} /></Animated.View>)}
      {onLarge ? <Pressable accessibilityRole="button" accessibilityLabel={$t(K + 'large', 'See this side large')} onPress={() => onLarge(now.current)} style={{ position: 'absolute', right: 10, top: 10, width: 44, height: 44, borderRadius: 22, backgroundColor: 'rgba(0,0,0,0.42)', alignItems: 'center', justifyContent: 'center' }}><Icon name="search" size={19} color="#fff" /></Pressable> : null}</View>
    <View accessible={false} importantForAccessibility="no-hide-descendants" style={{ height: 40, alignItems: 'center', justifyContent: 'center', marginTop: 4 }}>
      <Svg width={rx * 2 + 24} height={40}><Ellipse cx={rx + 12} cy={20} rx={rx} ry={ry} fill="none" stroke={C.line} strokeWidth={3} /><Path d={`M12 20 A ${rx} ${ry} 0 0 0 ${rx * 2 + 12} 20`} fill="none" stroke={C.violet} strokeWidth={3} strokeLinecap="round" opacity={0.55} /></Svg>
      {n > 1 ? <Animated.View style={{ position: 'absolute', width: 20, height: 20, borderRadius: 10, backgroundColor: C.violet, borderWidth: 3, borderColor: C.surface, elevation: 3, transform: [{ translateX: f.interpolate({ inputRange: dots.map((_, i) => i), outputRange: dots.map(d => d[0]) }) }, { translateY: f.interpolate({ inputRange: dots.map((_, i) => i), outputRange: dots.map(d => d[1]) }) }] }} /> : null}</View>
    {!used ? <Text style={[T.small, { textAlign: 'center' }]}>{$t(K + 'drag', 'Drag to turn it')}</Text> : null}</View>;
}

/** Round the first picture of a product: a button that brings the turning one. Nothing is fetched while the part is off, and the photos only after a tap. */
type RoundProps = { id: string; name: string; ratio: number; /** which photo is chosen below: another one closes the turning picture */ at?: number; children: React.ReactNode };
export function TurnRound(p: RoundProps) { const on = useSwitch('spinView'); return on && p.id ? <Round key={p.id} {...p} /> : <>{p.children}</>; }
function Round({ id, name, ratio, at, children }: RoundProps) {
  const [l, setL] = useState<string[]>([]), [open, setOpen] = useState(false), [see, setSee] = useState<ViewerSource | null>(null); useEffect(() => { let on = true; call<{ pictures: string[] }>('GET', `/shop/products/${encodeURIComponent(id)}/spin`).then(r => on && setL(r.pictures ?? [])).catch(() => { /* then only the photos are there */ }); return () => { on = false; }; }, [id]); useEffect(() => setOpen(false), [at]);
  const uris = useMemo(() => l.map(u => picture(mediaUri(u) ?? u, 640)), [l]); if (l.length < LEAST) return <>{children}</>;
  if (!open) return <View>{children}<Pressable accessibilityRole="button" accessibilityLabel={$t(K + 'turn', 'Turn it round')} onPress={() => setOpen(true)} style={{ position: 'absolute', left: 12, bottom: 12, minHeight: 44, borderRadius: 22, paddingHorizontal: 14, flexDirection: 'row', alignItems: 'center', gap: 8, backgroundColor: 'rgba(20,16,40,0.72)' }}><RoundMark /><Text style={{ color: '#fff', fontWeight: '800', fontSize: vfs(13.5) }}>{$t(K + 'turn', 'Turn it round')}</Text></Pressable></View>;
  return <View><TurnView uris={uris} ratio={ratio} name={name} onLarge={i => { const all = l.map((u, k) => ({ key: String(k), kind: 'image' as const, uri: mediaUri(u) ?? u })); setSee({ currentKey: String(uris.length === l.length ? i : Math.min(l.length - 1, i * 2)), items: all }); }} /><View style={{ alignItems: 'center', marginTop: S.xs }}><Chip icon="image" label={$t(K + 'photos', 'Back to the photos')} onPress={() => setOpen(false)} /></View>{see ? <MediaViewer source={see} onClose={() => setSee(null)} /> : null}</View>;
}
const RoundMark = () => <Svg width={24} height={18} viewBox="0 0 24 18" accessible={false}><Ellipse cx={12} cy={9} rx={10} ry={5.2} fill="none" stroke="#fff" strokeWidth={2} opacity={0.5} /><Path d="M3 11.6 C6 15.4 15 15.4 20 11.8 M20 11.8 l-4.2 -.6 M20 11.8 l-1.4 3.6" fill="none" stroke="#fff" strokeWidth={2} strokeLinecap="round" strokeLinejoin="round" /></Svg>;

type Way = 'walk' | 'plate' | 'tap';
let Motion: any = null; try { Motion = Platform.OS === 'web' ? null : require('expo-sensors').DeviceMotion; } catch { /* not in this build */ }
const Cam: any = Platform.OS === 'web' ? WebCam : (() => { try { return require('expo-camera'); } catch { return null; } })();
const useCamPermission: () => [any, () => Promise<any>] = Cam ? Cam.useCameraPermissions : () => [null, async () => null];
/** The camera of the store: a ring with one place for each photo; it takes them by itself while one walks round the thing or turns it on a plate. */
function Shoot({ n, onDone, onClose }: { n: number; onDone: (l: Copy[]) => void; onClose: () => void }) {
  const [perm, ask] = useCamPermission(); const calm = useReduceMotion();
  const [way, setWay] = useState<Way>(Motion ? 'walk' : 'tap'), [going, setGoing] = useState(false), [l, setL] = useState<Copy[]>([]), [ghost, setGhost] = useState(true), [say, setSay] = useState<'' | 'fast' | 'turn' | 'still'>(''), [size, setSize] = useState<string | undefined>(), [err, setErr] = useState('');
  const cam = useRef<any>(null), live = useRef(true), taking = useRef(false), angle = useRef(0), last = useRef(0), have = useRef<Copy[]>([]), dot = useRef(new Animated.Value(0)).current, flash = useRef(new Animated.Value(0)).current, kept = useRef(false); have.current = l;
  useEffect(() => { live.current = true; if (Cam && !perm?.granted) void ask(); stayAwake(true, 'spin'); return () => { live.current = false; stayAwake(false, 'spin'); if (!kept.current) have.current.forEach(x => forget(x.uri)); }; }, []);
  const snap = useCallback(async () => {
    if (taking.current || !cam.current || have.current.length >= n) return; taking.current = true; setErr('');
    try { const p = await cam.current.takePictureAsync({ quality: 0.8, shutterSound: false }); if (!live.current || !p?.uri) return; buzz(); if (!calm) { flash.setValue(0.7); Animated.timing(flash, { toValue: 0, duration: DUR.quick, useNativeDriver: true }).start(); }
      const first = have.current[0], c = await smallCopy(p.uri, p.width, p.height, SIDE, first ? first.w / first.h : 0) ?? { uri: p.uri, w: p.width, h: p.height }; if (c.uri !== p.uri) forget(p.uri); if (!live.current) { forget(c.uri); return; } have.current = [...have.current, c]; setL(have.current); last.current = Date.now(); }
    catch (e: any) { setGoing(false); setErr(e?.message ?? $t(K + 'no_photo', 'The photo could not be taken. Try again.')); } finally { taking.current = false; }
  }, [n, calm]);
  useEffect(() => { if (l.length >= n) { kept.current = true; setGoing(false); onDone(l); } }, [l, n]);
  // walking round: the phone feels how far one has gone and takes the next photo at each step
  useEffect(() => { if (!going || way !== 'walk' || !Motion) return; let t = Date.now(), fastSince = 0; Motion.setUpdateInterval(60); const s = Motion.addListener((m: any) => { const g = m?.accelerationIncludingGravity, at = Date.now(), dt = Math.min(250, at - t); t = at; if (!g) return; const v = roundSpeed([g.x ?? 0, g.y ?? 0, g.z ?? 0], axesOf(m.rotationRate, Platform.OS)); angle.current += v * dt / 1000; dot.setValue(Math.min(360, Math.abs(angle.current)));
      const quick = Math.abs(v) > TOO_FAST; if (quick) fastSince ||= at; else fastSince = 0; setSay(fastSince && at - fastSince > 250 ? 'fast' : ''); if (!quick && due(angle.current, have.current.length, n)) void snap(); }); return () => { s.remove(); setSay(''); }; }, [going, way, n, snap]);
  // on a plate: a moment to turn it, a moment to stand still, then the photo
  useEffect(() => { if (!going || way !== 'plate') return; last.current = have.current.length ? Date.now() : 0; const s = setInterval(() => { if (taking.current) return; const b = plateBeat(Date.now() - last.current, 3); dot.setValue(360 * Math.min(n, have.current.length - (b.part === 'photo' ? 0 : 1) + b.share) / n); setSay(b.part === 'photo' ? '' : b.part); if (b.part === 'photo') void snap(); }, 80); return () => { clearInterval(s); setSay(''); }; }, [going, way, n, snap]);
  const reset = () => { have.current.forEach(x => forget(x.uri)); setL([]); angle.current = 0; dot.setValue(0); setGoing(false); setErr(''); };
  const start = () => { if (way === 'tap') return void snap(); if (going) return setGoing(false); setGoing(true); if (way === 'walk' && !have.current.length) { angle.current = 0; void snap(); } };
  const leave = async () => { if (have.current.length < 3 || await confirm({ title: $t(K + 'leave_t', 'Stop here?'), message: $t(K + 'leave_m', 'The photos you have taken now are not kept.'), ok: $t(K + 'leave_ok', 'Stop'), destructive: true })) onClose(); };
  const R0 = 62, R = R0 - 10, seat = (i: number, r: number): [number, number] => { const a = 2 * Math.PI * i / n - Math.PI / 2; return [R0 + Math.cos(a) * r, R0 + Math.sin(a) * r]; }, top = (initialWindowMetrics?.insets.top ?? 0) + 8, low = (initialWindowMetrics?.insets.bottom ?? 0) + 16, white = { color: '#fff' as const };
  const words = say === 'fast' ? $t(K + 'slow', 'A little slower') : say === 'turn' ? $t(K + 'now_turn', 'Turn it a little') : say === 'still' ? $t(K + 'now_still', 'Hold still') : going ? $t(K + 'walk_on', 'Keep going, slowly') : way === 'walk' ? $t(K + 'walk_how', 'Keep the thing in the middle and walk round it once.') : way === 'plate' ? $t(K + 'plate_how', 'Leave the phone where it is. Turn the thing a little after each photo.') : $t(K + 'tap_how', 'Tap for each photo, going round step by step.');
  return <MoModal visible transparent={false} onRequestClose={leave}><View style={{ flex: 1, backgroundColor: '#000' }}>
    {perm?.granted && Cam ? <Cam.CameraView ref={cam} style={abs} facing="back" animateShutter={false} pictureSize={size} onCameraReady={() => { const f = cam.current?.getAvailablePictureSizesAsync; if (f && !size) Promise.resolve(f.call(cam.current)).then((x: string[]) => live.current && setSize(sizeFor(x ?? [], SIDE))).catch(() => { /* the camera's own size */ }); }} />
      : <View style={{ flex: 1, justifyContent: 'center', padding: S.lg, gap: S.md }}><Text style={[T.body, white, { textAlign: 'center' }]}>{$t(K + 'cam_off', 'LoopVib may not use the camera yet. Allow it, or choose photos you already have.')}</Text>{perm?.canAskAgain !== false && Cam ? <Btn title={$t(K + 'cam_ask', 'Allow the camera')} onPress={() => void ask()} /> : null}</View>}
    {ghost && l.length && perm?.granted ? <Image pointerEvents="none" source={{ uri: l[l.length - 1].uri }} fadeDuration={0} style={[abs, { opacity: 0.26 }]} resizeMode="cover" /> : null}
    <View pointerEvents="none" style={[abs, { alignItems: 'center', justifyContent: 'center' }]}><View style={{ width: '66%', aspectRatio: 0.86, borderRadius: 28, borderWidth: 1.5, borderColor: 'rgba(255,255,255,0.55)', borderStyle: 'dashed' }} /></View>
    <Animated.View pointerEvents="none" style={[abs, { backgroundColor: '#fff', opacity: flash }]} />
    <View style={{ position: 'absolute', top, left: S.md, right: S.md, flexDirection: 'row', justifyContent: 'space-between' }}><Round44 icon="close" label={$t(K + 'close', 'Close the camera')} onPress={leave} /><View style={{ flexDirection: 'row', gap: S.sm }}><Round44 icon="layers" on={ghost} label={$t(K + 'ghost', 'Show the last photo faintly, to line up the next')} onPress={() => setGhost(!ghost)} />{l.length ? <Round44 icon="undo" label={$t(K + 'over', 'Start again')} onPress={reset} /> : null}</View></View>
    <View style={{ position: 'absolute', left: S.md, right: S.md, bottom: low, alignItems: 'center', gap: S.md }}>
      <View accessibilityLiveRegion="polite" style={{ backgroundColor: say === 'fast' ? '#C4401F' : 'rgba(0,0,0,0.55)', borderRadius: 18, paddingHorizontal: 16, paddingVertical: 9 }}><Text style={[T.body, white, { textAlign: 'center', fontWeight: '700' }]}>{err || words}</Text></View>
      <Pressable accessibilityRole="button" accessibilityLabel={`${way === 'tap' ? $t(K + 'take', 'Take a photo') : going ? $t(K + 'pause', 'Pause') : $t(K + 'begin', 'Start')}. ${$t(K + 'n_of', '{a} of {b} photos').replace('{a}', String(l.length)).replace('{b}', String(n))}`} disabled={!perm?.granted} onPress={start} style={{ width: R0 * 2, height: R0 * 2, opacity: perm?.granted ? 1 : 0.4 }}>
        <Svg width={R0 * 2} height={R0 * 2}><Circle cx={R0} cy={R0} r={R} fill="rgba(0,0,0,0.35)" stroke="rgba(255,255,255,0.25)" strokeWidth={7} />{Array.from({ length: n }, (_, i) => { const [x, y] = seat(i, R); return <Circle key={i} cx={x} cy={y} r={i < l.length ? 4.4 : 2.6} fill={i < l.length ? '#7CF2B5' : '#fff'} opacity={i < l.length ? 1 : 0.7} />; })}</Svg>
        {way !== 'tap' ? <Animated.View pointerEvents="none" style={[abs, { alignItems: 'center', transform: [{ rotate: dot.interpolate({ inputRange: [0, 360], outputRange: ['0deg', '360deg'], extrapolate: 'clamp' }) }] }]}><View style={{ marginTop: 2, width: 16, height: 16, borderRadius: 8, backgroundColor: '#8B6CFF', borderWidth: 3, borderColor: '#fff' }} /></Animated.View> : null}
        <View pointerEvents="none" style={[abs, { alignItems: 'center', justifyContent: 'center' }]}><View style={{ width: 74, height: 74, borderRadius: going ? 24 : 37, backgroundColor: going ? '#fff' : '#6C46F2', alignItems: 'center', justifyContent: 'center' }}>{going ? <Icon name="pause" size={26} color="#161226" /> : <Icon name={way === 'tap' ? 'camera' : 'play'} size={26} color="#fff" />}</View></View></Pressable>
      <Text style={[T.small, white]}>{$t(K + 'n_of', '{a} of {b} photos').replace('{a}', String(l.length)).replace('{b}', String(n))}</Text>
      {!going && !l.length ? <View style={[wrap, { justifyContent: 'center' }]}>{([['walk', $t(K + 'w_walk', 'Walk round it')], ['plate', $t(K + 'w_plate', 'Turn the thing')], ['tap', $t(K + 'w_tap', 'Photo by photo')]] as [Way, string][]).filter(([k]) => k !== 'walk' || Motion).map(([k, name]) => <Chip key={k} label={name} active={way === k} onPress={() => setWay(k)} />)}</View> : null}
      {l.length >= LEAST && !going ? <Btn small icon="check" title={$t(K + 'enough', 'These are enough')} onPress={() => { kept.current = true; onDone(l); }} /> : null}</View>
  </View></MoModal>;
}
const Round44 = ({ icon, label, onPress, on }: { icon: any; label: string; onPress: () => void; on?: boolean }) => <Pressable accessibilityRole="button" accessibilityLabel={label} accessibilityState={on === undefined ? undefined : { selected: on }} onPress={onPress} style={{ width: 46, height: 46, borderRadius: 23, backgroundColor: on ? 'rgba(108,70,242,0.9)' : 'rgba(0,0,0,0.45)', alignItems: 'center', justifyContent: 'center' }}><Icon name={icon} size={20} color="#fff" /></Pressable>;

type Look = { pictures: string[]; state: 'none' | 'wait' | 'open' | 'off'; note: string | null; most: number; least: number; may: boolean; left: number };
/** The store's page for one product: take or choose the photos, turn them, put them in order, send them. */
export function SpinMake({ route }: any) {
  const id = String(route?.params?.id ?? ''), pid = String(route?.params?.product ?? ''), on = useSwitch('spinView'), { store } = useStore(id), path = `/shop/stores/${encodeURIComponent(id)}/products/${encodeURIComponent(pid)}/spin`; const { v, err, load, set } = useLoad<Look>(on && id && pid ? () => call<Look>('GET', path) : null, [on, path]); const { toast, show } = useToast();
  const cap = mostOf(Math.min(useMost('spinPhotos', 24), v?.most ?? 36)), choices = STOPS.filter(x => x <= cap), [n, setN] = useState(16), want = Math.min(n, cap), [shoot, setShoot] = useState(false), [l, setL] = useState<Copy[]>([]), [at, setAt] = useState({ i: 0 }), [busy, setBusy] = useState(''), [part, setPart] = useState(0); const sent = useRef(new Map<string, string>()), alive = useRef(true), mine = useRef<Copy[]>([]); mine.current = l;
  useEffect(() => { alive.current = true; return () => { alive.current = false; mine.current.forEach(x => forget(x.uri)); }; }, []);
  const old = useMemo(() => (v?.pictures ?? []).map(u => picture(mediaUri(u) ?? u, 640)), [v?.pictures]), uris = useMemo(() => l.map(x => x.uri), [l]), wrong = fault(l, cap), title = $t(K + 'title', 'Turn it round'); if (!on) return <Off title={title} />;
  const choose = async () => { if (busy) return; try { const got = await pickMany('gallery', { allow: 'images', max: cap }); if (!got.length) return; const out: Copy[] = []; for (const g of got) { setBusy($t(K + 'b_ready', 'Getting photo {a} of {b} ready…').replace('{a}', String(out.length + 1)).replace('{b}', String(got.length))); const c = await smallCopy(g.uri, g.width ?? 1, g.height ?? 1, SIDE, out[0] ? out[0].w / out[0].h : 0); if (!alive.current) return; out.push(c ?? { uri: g.uri, w: g.width ?? 1, h: g.height ?? 1 }); } sent.current.clear(); setL(out); setAt({ i: 0 }); } catch (e) { show(failed(e), 'err'); } finally { if (alive.current) setBusy(''); } };
  const send = async () => { if (busy || wrong) return; try { let all = 0; const sizes: number[] = []; for (const x of l) { const s = await fileSize(x.uri); sizes.push(s); all += s; } if (!(await okToUploadNow(all, 'glow'))) return; let done = 0; setPart(0); setBusy($t(K + 'b_send', 'Sending…')); stayAwake(true, 'spin-send');
    for (const [i, x] of l.entries()) { if (!sent.current.has(x.uri)) { const r = await uploadResumable({ uri: x.uri, name: `turn-${i + 1}.jpg`, mime: 'image/jpeg', size: sizes[i] }, {}, () => {}, p => alive.current && setPart((done + p * sizes[i]) / Math.max(1, all))); if (!r?.url) throw new Error($t(K + 'no_send', 'One photo did not get through. Press again: it goes on from there.')); sent.current.set(x.uri, r.url); } done += sizes[i]; if (alive.current) setPart(done / Math.max(1, all)); }
    const r = await call<Look>('PUT', path, { pictures: l.map(x => sent.current.get(x.uri)!) }, 30000); if (!alive.current) return; l.forEach(x => forget(x.uri)); sent.current.clear(); setL([]); set(r); show(r.state === 'wait' ? $t(K + 'ok_wait', 'Sent. Staff look at the photos first.') : $t(K + 'ok_open', 'People can turn it now.')); }
    catch (e) { if (alive.current) show(e instanceof ApiError && e.status === 0 ? $t(K + 'no_net', 'No connection. Press again when you are online: it goes on from there.') : failed(e), 'err'); } finally { stayAwake(false, 'spin-send'); if (alive.current) setBusy(''); } };
  const drop = async () => { if (!(await confirm({ title: $t(K + 'drop_t', 'Remove the turning photos?'), message: $t(K + 'drop_m', 'The other photos of the product stay.'), ok: $t(K + 'drop_ok', 'Remove'), destructive: true }))) return; try { await call('DELETE', path); load(); } catch (e) { show(failed(e), 'err'); } };
  const cut = () => { const x = l[at.i]; forget(x.uri); setL(l.filter((_, k) => k !== at.i)); setAt({ i: Math.max(0, Math.min(at.i, l.length - 2)) }); }, first = () => { setL([...l.slice(at.i), ...l.slice(0, at.i)]); setAt({ i: 0 }); }, flip = () => { setL([l[0], ...l.slice(1).reverse()]); setAt({ i: 0 }); };
  const why = wrong === 'few' ? $t(K + 'e_few', 'At least {n} photos are needed.').replace('{n}', String(LEAST)) : wrong === 'many' ? $t(K + 'e_many', 'At most {n} photos.').replace('{n}', String(cap)) : wrong === 'shape' ? $t(K + 'e_shape', 'Some photos have another shape. Take them all with the phone held the same way.') : wrong === 'twice' ? $t(K + 'e_twice', 'One photo is there twice.') : '';
  return <View style={{ flex: 1 }}><Frame id={id} page="ShopStoreProducts" store={store} title={title} sub={$t(K + 'sub', 'Buyers see the product from all sides')}><Wait v={v} err={err} load={load} />
    {v && !v.may ? <Card><Text style={T.body}>{$t(K + 'not_may', 'For now this is for stores with a checked business.')}</Text></Card> : null}
    {v && l.length ? <Card style={{ gap: S.sm }}><TurnView uris={uris} ratio={l[0].w / l[0].h} name={title} hint={false} go={at} onRest={i => setAt({ i })} />
      <ScrollView horizontal showsHorizontalScrollIndicator={false} contentContainerStyle={{ gap: 6, paddingVertical: 4 }}>{l.map((x, i) => <Pressable key={x.uri} accessibilityRole="button" accessibilityState={{ selected: i === at.i }} accessibilityLabel={$t(K + 'photo_n', 'Photo {n}').replace('{n}', String(i + 1))} onPress={() => setAt({ i })} style={{ borderRadius: 12, borderWidth: 3, borderColor: i === at.i ? C.violet : 'transparent' }}><Image source={{ uri: x.uri }} resizeMethod="resize" fadeDuration={0} style={{ width: 52, height: 52, borderRadius: 9, backgroundColor: C.track }} /></Pressable>)}</ScrollView>
      <View style={wrap}><Chip icon="trash" label={$t(K + 'cut', 'Take this one out')} onPress={cut} /><Chip icon="flag" label={$t(K + 'front', 'This is the front')} onPress={first} /><Chip icon="undo" label={$t(K + 'flip', 'Turn the other way')} onPress={flip} /></View>
      {why ? <Text accessibilityLiveRegion="polite" style={[T.small, { color: C.danger }]}>{why}</Text> : null}{busy ? <><Bar pct={Math.round(part * 100)} /><Note>{busy}</Note></> : null}
      <Btn icon="send" title={$t(K + 'send', 'Put it on the product')} disabled={!!busy || !!wrong} onPress={send} /><Btn kind="ghost" title={$t(K + 'again', 'Take new photos')} disabled={!!busy} onPress={() => { l.forEach(x => forget(x.uri)); sent.current.clear(); setL([]); }} /></Card> : null}
    {v && v.may && !l.length ? <>
      {old.length ? <Card style={{ gap: S.sm, marginBottom: S.md }}><View style={wrap}><Tag label={v.state === 'open' ? $t(K + 's_open', 'People can turn it') : v.state === 'wait' ? $t(K + 's_wait', 'Being checked') : $t(K + 's_off', 'Not shown')} />{v.note ? <Text style={T.body}>{v.note}</Text> : null}</View><TurnView uris={old} name={title} ratio={1} /><Btn kind="ghost" icon="trash" title={$t(K + 'drop_ok', 'Remove')} onPress={drop} /></Card> : null}
      <Card style={{ gap: S.md }}><Head>{old.length ? $t(K + 'new', 'New photos') : $t(K + 'how', 'Walk round it once')}</Head><Text style={T.body}>{$t(K + 'how_w', 'Put the thing in good light. Press the round button and walk slowly round it: the camera takes each photo by itself at the right place.')}</Text>
        <Text style={T.small}>{$t(K + 'how_many', 'How many photos?')}</Text><Segmented options={choices.map(x => ({ key: String(x), label: String(x) }))} value={String(want)} onChange={(x: string) => setN(Number(x))} /><Note>{$t(K + 'more_smooth', 'More photos turn more smoothly and need more room. Your store has about {n} MB left.').replace('{n}', String(v.left))}</Note>
        <Btn icon="camera" title={$t(K + 'open_cam', 'Open the camera')} disabled={!!busy} onPress={() => setShoot(true)} /><Btn kind="ghost" icon="image" title={$t(K + 'gallery', 'Choose photos I have')} disabled={!!busy} onPress={choose} />{busy ? <Note>{busy}</Note> : null}</Card></> : null}
  </Frame>{shoot ? <Shoot n={want} onClose={() => setShoot(false)} onDone={x => { sent.current.clear(); setL(x); setAt({ i: 0 }); setShoot(false); }} /> : null}{toast}</View>;
}
