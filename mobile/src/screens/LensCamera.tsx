/* The 30 face lenses (owner 26 Dec; features.faceLens30, OFF): they take the place of the 12 drawn tints on the same screen while the switch is on. Swipe or tap
   to change the lens, take a photo, then change the lens, its size and its place on the finished photo before it goes to Create. Also on a photo you already have.
   Faces are found on this phone; no picture, face or measurement is sent. A video with a lens isn't possible yet: the screen says so by offering a photo only. */
import React, { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import { ActivityIndicator, FlatList, Image, PanResponder, Platform, Pressable, StyleSheet, Text, TextInput, View, useWindowDimensions } from 'react-native';
import { useIsFocused } from '@react-navigation/native';
import { useSafeAreaInsets } from 'react-native-safe-area-context';
import { type CameraRef, useCameraDevice, useCameraPermission, usePhotoOutput } from 'react-native-vision-camera';
import { Camera } from 'react-native-vision-camera-face-detector';
import { Icon } from '../components/Icon';
import { LensStage, type LensHandle } from '../components/LensStage';
import { LightStatusBar } from '../components/LightStatusBar';
import { SlideBar } from '../components/SlideBar';
import { Btn, Header, Screen } from '../components/UI';
import { OffNote } from '../components/OffNote';
import { t as $t } from '../lib/config';
import { type Lens30 } from '../lib/lens30';
import { type Found, bakeLens, facesIn, found, lensTiles } from '../lib/lensPhoto';
import { pickMedia } from '../lib/media';
import { reduceMotion } from '../lib/motion';
import { lensJumps } from '../lib/snapFirst';
import { letGo, swiped } from '../lib/newLooks';
import { useEngineValues } from '../lib/socialEngines';
import { S, T, vfs } from '../theme/tokens';

const K = 'app.screens.LensCamera.'; type Pic = { uri: string; w: number; h: number };
const sizeOf = (uri: string) => new Promise<Pic>((ok, no) => Image.getSize(uri, (w, h) => ok({ uri, w, h }), no)); const url = (p: string) => (p.startsWith('file://') ? p : `file://${p}`);
const drop = (uri: string) => { import('expo-file-system/legacy').then((F: any) => F.deleteAsync(uri, { idempotent: true })).catch(() => {}); };
const Round = ({ icon, label, onPress, disabled }: { icon: string; label: string; onPress: () => void; disabled?: boolean }) => <Pressable onPress={onPress} disabled={disabled} accessibilityRole="button" accessibilityLabel={label} style={({ pressed }) => ({ width: 48, height: 48, borderRadius: 24, alignItems: 'center', justifyContent: 'center', backgroundColor: 'rgba(14,11,20,.55)', opacity: disabled ? 0.4 : pressed ? 0.7 : 1 })}><Icon name={icon as any} size={22} color="#fff" /></Pressable>;

export function LensCamera({ navigation, list, start, to }: { navigation: any; list: Lens30[]; /** the lens tapped in the camera (snapFirst) */ start?: string; /** a story or a post */ to?: string }) {
  const focused = useIsFocused(); const ins = useSafeAreaInsets(); const win = useWindowDimensions(); const own = useEngineValues('faceLens30'); const perm = useCameraPermission(); const [front, setFront] = useState(true); const device = useCameraDevice(front ? 'front' : 'back');
  const out = usePhotoOutput({ containerFormat: 'jpeg', quality: 0.92 } as any); const outputs = useMemo(() => (Platform.OS === 'ios' ? [out] : []), [out]);
  const [id, setId] = useState((list.find(l => l.id === start) ?? list[0])?.id); const cur = list.find(l => l.id === id) ?? list[0], jumps = lensJumps(list); const [size, setSize] = useState(own.lensSize); const [word, setWord] = useState(''); const [pic, setPic] = useState<Pic | null>(null); const [busy, setBusy] = useState(false); const [err, setErr] = useState<string | null>(null); const [seen, setSeen] = useState(false); const [tiles, setTiles] = useState<Awaited<ReturnType<typeof lensTiles>>>(null);
  const cam = useRef<CameraRef | null>(null); const live = useRef<Found[]>([]); const fixed = useRef<Found[]>([]); const shift = useRef({ x: 0, y: 0 }); const handle = useRef<LensHandle | null>(null); const row = useRef<FlatList<Lens30>>(null);
  useEffect(() => { let on = true; const w = setTimeout(() => { lensTiles(list).then(t => { if (on) setTiles(t); }); }, 400); return () => { on = false; clearTimeout(w); }; }, [list]);
  const toCur = (animated: boolean) => { const i = list.findIndex(l => l.id === cur?.id); if (i >= 0) row.current?.scrollToIndex({ index: i, viewPosition: 0.5, animated }); };
  useEffect(() => { toCur(!reduceMotion()); }, [cur?.id, list]);      // and once more when the row knows its width (onLayout): before that, "the middle" is the left edge and the lens in use lies half off the screen
  // the finished photo as large as fits, the camera over the whole screen
  const k = pic ? Math.min(win.width / pic.w, (win.height - ins.top - ins.bottom - 330) / pic.h) : 1; const W = pic ? Math.round(pic.w * k) : win.width, H = pic ? Math.round(pic.h * k) : win.height;
  const shot = useCallback(async () => { if (Platform.OS !== 'android' || !cam.current) return null; const img = await cam.current.takeSnapshot(); const uri = url(await img.saveToTemporaryFileAsync('jpg', 70)); return { uri, done: () => drop(uri) }; }, []);
  const open = async (p: Pic, mine: boolean) => {
    let f: Found[] = []; try { f = await facesIn(p.uri); } catch { /* the lens can be put in place by hand */ } const z = Math.min(win.width / p.w, (win.height - ins.top - ins.bottom - 330) / p.h); const q = (a?: { x: number; y: number }) => (a ? { x: a.x * z, y: a.y * z } : undefined);
    fixed.current = f.length ? f.map(({ face: a, eyes }) => ({ eyes, face: { ...a, x: a.x * z, y: a.y * z, width: a.width * z, height: a.height * z, leftEye: q(a.leftEye), rightEye: q(a.rightEye), nose: q(a.nose), mouth: q(a.mouth) } })) : [{ eyes: {}, face: { x: p.w * z * 0.32, y: p.h * z * 0.25, width: p.w * z * 0.36, height: p.w * z * 0.46 } }];
    shift.current = { x: 0, y: 0 }; setErr(f.length ? null : mine ? $t(K + 'no_face_photo', 'No face was found in this photo. Drag the lens to where it belongs.') : $t(K + 'no_face_shot', 'No face was found. Drag the lens to where it belongs.')); setPic(p); };
  const take = async () => { if (busy) return; setBusy(true); setErr(null); try { let uri: string; if (Platform.OS === 'ios') uri = url((await out.capturePhotoToFile({}, {})).filePath); else { const img = await cam.current!.takeSnapshot(); uri = url(await img.saveToTemporaryFileAsync('jpg', 94)); } await open(await sizeOf(uri), false); } catch { setErr($t(K + 'no_photo', 'The photo could not be taken. Try again.')); } setBusy(false); };
  const choose = async () => { if (busy) return; try { const f = await pickMedia('gallery', 'images'); if (!f) return; setBusy(true); await open(f.width && f.height ? { uri: f.uri, w: f.width, h: f.height } : await sizeOf(f.uri), true); } catch (e: any) { setErr(e?.message ?? $t(K + 'no_open', 'This photo could not be opened')); } setBusy(false); };
  const use = async () => { if (busy || !pic || !handle.current) return; setBusy(true); setErr(null); try { const r = await bakeLens(pic, handle.current.layers(), W, H); if (!r) throw new Error('lens'); const { madeFile } = await import('../lib/artTray'); const f = await madeFile(r, `lens-${Date.now()}.jpg`); navigation.navigate('Main', { screen: 'Create', params: { captured: [f], ...(to === 'story' ? { mode: 'story' } : {}) } }, { pop: true }); } catch { setErr($t(K + 'no_save', 'The photo with this lens could not be made on this phone')); setBusy(false); } };
  const keys = useMemo(() => list.map(l => l.id), [list]); const now = useRef({ keys, id: cur?.id, still: !!pic, from: { x: 0, y: 0 } }); Object.assign(now.current, { keys, id: cur?.id, still: !!pic });
  const pan = useRef(PanResponder.create({ onMoveShouldSetPanResponder: (_e, g) => (now.current.still ? Math.hypot(g.dx, g.dy) > 4 : Math.abs(g.dx) > 12 && Math.abs(g.dx) > Math.abs(g.dy) * 1.4), onPanResponderTerminationRequest: () => false, onPanResponderGrant: () => { now.current.from = { ...shift.current }; },
    onPanResponderMove: (_e, g) => { if (now.current.still) shift.current = { x: now.current.from.x + g.dx, y: now.current.from.y + g.dy }; }, onPanResponderRelease: (_e, g) => { if (now.current.still || !now.current.id) return; const go = letGo(g.dx, g.vx, 260); if (go) setId(swiped(now.current.keys, now.current.id, go)); } })).current;
  const title = $t(K + 'title', 'Face lenses');
  if (!cur) return <Screen><Header title={title} /><OffNote text={$t(K + 'off', "Face lenses aren't available right now.")} of={['faceLenses', 'faceLens30']} /></Screen>;
  if (!pic && !perm.hasPermission) return <Screen><Header title={title} /><Text style={T.body}>{$t(K + 'why_camera', 'Face lenses use your camera. Your face is found on this phone only and is never sent anywhere.')}</Text>
    <Btn title={$t(K + 'allow', 'Allow camera')} onPress={() => { perm.requestPermission().catch(() => {}); }} style={{ marginTop: S.md }} /><Btn title={$t(K + 'from_gallery', 'Use a photo you have')} kind="ghost" onPress={choose} style={{ marginTop: S.sm }} /></Screen>;
  const word13 = { color: '#fff', fontSize: vfs(13), textShadowColor: 'rgba(0,0,0,.6)', textShadowRadius: 4 } as const;
  return <View style={{ flex: 1, backgroundColor: '#0E0B14' }}><LightStatusBar />
    <View {...pan.panHandlers} accessible accessibilityRole="adjustable" accessibilityLabel={`${cur.name}. ${cur.does}`} accessibilityActions={[{ name: 'increment' }, { name: 'decrement' }]} onAccessibilityAction={e => setId(swiped(keys, cur.id, e.nativeEvent.actionName === 'increment' ? 1 : -1))}
      style={pic ? { width: W, height: H, alignSelf: 'center', marginTop: ins.top + 60, borderRadius: 18, overflow: 'hidden', backgroundColor: '#1D1826' } : StyleSheet.absoluteFill}>
      {!pic && device ? <Camera ref={cam as any} style={StyleSheet.absoluteFill} device={device} isActive={focused} cameraFacing={front ? 'front' : 'back'} outputs={outputs} autoMode runLandmarks runClassifications performanceMode="fast"
        onFacesDetected={(fs: any[]) => { live.current = fs.map(found).sort((a, b) => b.face.width - a.face.width).slice(0, 3); if (fs.length > 0 !== seen) setSeen(fs.length > 0); }} onError={() => { live.current = []; }} /> : null}
      {focused || pic ? <LensStage key={pic ? pic.uri : 'live'} id={cur.id} found={pic ? fixed : live} W={W} H={H} size={size} grip={own.lensHold} word={word.toUpperCase()} photo={pic?.uri} shift={pic ? shift : undefined} shot={pic ? undefined : shot} onError={setErr} handle={handle} /> : null}
    </View>
    <View style={{ position: 'absolute', top: ins.top + S.xs, left: S.md, right: S.md, flexDirection: 'row', justifyContent: 'space-between', alignItems: 'center' }}>
      <Round icon={pic ? 'back' : 'close'} label={pic ? $t(K + 'again', 'Take another photo') : $t(K + 'close', 'Close')} disabled={busy} onPress={() => { if (pic) { setPic(null); setErr(null); live.current = []; } else navigation.goBack(); }} />
      {pic ? <Pressable onPress={use} disabled={busy} accessibilityRole="button" accessibilityState={{ busy }} style={{ minHeight: 48, minWidth: 92, borderRadius: 24, backgroundColor: '#fff', alignItems: 'center', justifyContent: 'center', paddingHorizontal: S.lg }}>{busy ? <ActivityIndicator color="#0E0B14" /> : <Text style={{ fontWeight: '800', color: '#0E0B14', fontSize: vfs(14) }}>{$t(K + 'use', 'Use')}</Text>}</Pressable> : null}
    </View>
    <View style={{ position: 'absolute', left: 0, right: 0, bottom: ins.bottom + S.md, gap: S.sm }}>
      <View style={{ paddingHorizontal: S.lg }}><Text style={{ ...word13, fontSize: vfs(20), fontWeight: '800' }} accessibilityLiveRegion="polite">{cur.name}</Text>
        <Text style={word13} accessibilityLiveRegion="polite">{err ?? (pic ? $t(K + 'drag', 'Drag the lens to move it') : !device ? $t(K + 'no_camera', 'No camera was found on this phone. Use a photo you have.') : seen ? cur.does : $t(K + 'look', 'Look at the camera'))}</Text></View>
      {pic || cur.id === 'lightVisor' ? <View style={{ paddingHorizontal: S.lg }}>{pic ? <SlideBar dark label={$t(K + 'size', 'Size')} min={70} max={140} step={5} value={size} onChange={setSize} /> : null}
        {cur.id === 'lightVisor' ? <TextInput value={word} onChangeText={setWord} maxLength={12} autoCapitalize="characters" autoCorrect={false} placeholder={$t(K + 'word', 'Your word, A to Z and 0 to 9')} placeholderTextColor="rgba(255,255,255,.7)" accessibilityLabel={$t(K + 'word', 'Your word, A to Z and 0 to 9')} style={{ color: '#fff', fontSize: vfs(15), minHeight: 44, borderRadius: 12, borderWidth: 1, borderColor: 'rgba(255,255,255,.5)', backgroundColor: 'rgba(14,11,20,.45)', paddingHorizontal: S.md }} /> : null}</View> : null}
      {jumps.length ? <View accessibilityRole="tablist" style={{ flexDirection: 'row', flexWrap: 'wrap', gap: S.sm, paddingHorizontal: S.lg }}>{jumps.map(j => { const on = j.key === (cur.family ?? 'thirty'), name = j.key === 'flat' ? $t(K + 'g_flat', 'Drawn') : j.key === 'deep' ? $t(K + 'g_deep', 'Solid') : j.key === 'tint' ? $t(K + 'g_tint', 'Colour') : $t(K + 'g_thirty', 'Classic');
        return <Pressable key={j.key} onPress={() => { setErr(null); setId(list[j.at].id); }} accessibilityRole="tab" accessibilityState={{ selected: on }} accessibilityLabel={name} style={{ minHeight: 44, justifyContent: 'center', paddingHorizontal: S.md, borderRadius: 22, borderWidth: 1, borderColor: on ? '#fff' : 'rgba(255,255,255,.4)', backgroundColor: on ? '#fff' : 'rgba(14,11,20,.45)' }}><Text style={{ color: on ? '#16121F' : '#fff', fontWeight: '700', fontSize: vfs(13) }}>{name}</Text></Pressable>; })}</View> : null}
      <FlatList ref={row} horizontal data={list} keyExtractor={l => l.id} showsHorizontalScrollIndicator={false} contentContainerStyle={{ paddingHorizontal: S.lg, gap: S.sm }} getItemLayout={(_d, i) => ({ length: 64 + S.sm, offset: S.lg + i * (64 + S.sm), index: i })} onScrollToIndexFailed={() => {}} onLayout={() => toCur(false)} accessibilityRole="radiogroup" extraData={[cur.id, tiles]}
        renderItem={({ item }) => { const n = tiles?.at[item.id] ?? -1, on = item.id === cur.id; return <Pressable onPress={() => { setErr(null); setId(item.id); }} accessibilityRole="radio" accessibilityState={{ checked: on }} accessibilityLabel={item.name} accessibilityHint={item.does} style={{ width: 64, height: 64, borderRadius: 32, overflow: 'hidden', borderWidth: on ? 3 : 1, borderColor: on ? '#fff' : 'rgba(255,255,255,.4)', backgroundColor: '#3A3247', alignItems: 'center', justifyContent: 'center' }}>
          {tiles && n >= 0 ? <Image source={{ uri: tiles.uri }} accessible={false} resizeMode="stretch" style={{ position: 'absolute', width: 64 * tiles.cols, height: 64 * tiles.rows, left: -64 * (n % tiles.cols), top: -64 * Math.floor(n / tiles.cols) }} /> : <Text numberOfLines={2} style={{ color: '#fff', fontSize: vfs(10), textAlign: 'center' }}>{item.name}</Text>}</Pressable>; }} />
      {pic ? null : <View style={{ flexDirection: 'row', justifyContent: 'space-around', alignItems: 'center' }}><Round icon="image" label={$t(K + 'from_gallery', 'Use a photo you have')} onPress={choose} disabled={busy} />
        <Pressable onPress={take} disabled={busy || !device} accessibilityRole="button" accessibilityLabel={$t(K + 'take', 'Take a photo')} accessibilityState={{ busy }} style={({ pressed }) => ({ width: 76, height: 76, borderRadius: 38, borderWidth: 4, borderColor: '#fff', alignItems: 'center', justifyContent: 'center', transform: [{ scale: pressed ? 0.94 : 1 }], opacity: device ? 1 : 0.4 })}>{busy ? <ActivityIndicator color="#fff" /> : <View style={{ width: 58, height: 58, borderRadius: 29, backgroundColor: '#fff' }} />}</Pressable>
        <Round icon="loops" label={$t(K + 'turn', 'Turn the camera')} onPress={() => { live.current = []; setFront(f => !f); }} disabled={busy} /></View>}
    </View>
  </View>;
}
