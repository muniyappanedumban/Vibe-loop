/* The camera over the whole screen (features.snapFirst, OFF; lib/snapFirst.ts). It takes the place of the "New story" page with its Camera and Gallery buttons.
   The looks are the one list there is (LookPicker), the face lenses the 30 there are (LensCamera). What is taken goes into the media tray of the composer, so
   sending, drafts, who sees it and every check stay where they are. No camera or no permission: plain words, the gallery and words stay open. */
import React, { useEffect, useMemo, useRef, useState } from 'react';
import { ActivityIndicator, FlatList, Image, Linking, Platform, Pressable, StyleSheet, Text, View, useWindowDimensions } from 'react-native';
import { useIsFocused } from '@react-navigation/native';
import { t as $t, useConfig, useLimit } from '../lib/config';
import { useCameraPrefs } from '../lib/cameraPrefs';
import { useLens30 } from '../lib/lensList';
import { LENS30 } from '../lib/lens30';
import { useLowEdge } from '../lib/lowEdge';
import { TIMERS, VIDEO_SECS, allowedSecs } from '../lib/makeCamera';
import type { PickedMedia } from '../lib/media';
import { reduceMotion } from '../lib/motion';
import { Ev } from '../lib/motionEvent';
import { type RailItem, type SnapMode, railAt, railOf, snapModes } from '../lib/snapFirst';
import { useCover } from '../lib/cover';
import { topEdge } from '../lib/topEdge';
import { S, vfs } from '../theme/tokens';
import { Icon, type IconName } from './Icon';
import { LensOverlay, Media } from './Lens';
import { StatusBar } from 'expo-status-bar';
import { SwipeLooks, useLookList } from './LookPicker';
import { useTrueLooks } from './TrueLook';

const Cam: any = (() => { try { return require('expo-camera'); } catch { return null; } })();
const K = 'app.components.SnapCamera.', STEP = 74, FILM = Platform.OS !== 'web';
const PIC: any = require('../../assets/look-sample.jpg'); const SAMPLE: string | undefined = (Image as any).resolveAssetSource?.(PIC)?.uri ?? (typeof PIC === 'string' ? PIC : PIC?.uri);      // a drawn person, so a look can be judged before it is chosen
export const glass = 'rgba(14,11,20,.5)'; export const shade = { textShadowColor: 'rgba(0,0,0,.6)', textShadowRadius: 4 } as const;
export const RoundBtn = ({ icon, label, onPress, on, size = 48, word }: { icon: IconName; label: string; onPress: () => void; on?: boolean; size?: number; word?: string }) => <Pressable onPress={onPress} accessibilityRole="button" accessibilityLabel={label} accessibilityState={{ selected: !!on }}
  style={({ pressed }) => ({ width: size, height: size, borderRadius: size / 2, alignItems: 'center', justifyContent: 'center', backgroundColor: on ? '#fff' : glass, opacity: pressed ? 0.7 : 1 })}>
  {word ? <Text style={{ color: on ? '#0E0B14' : '#fff', fontWeight: '800', fontSize: vfs(14) }}>{word}</Text> : <Icon name={icon} size={22} color={on ? '#0E0B14' : '#fff'} />}</Pressable>;

type Props = { navigation: any; mode: SnapMode; onMode: (m: SnapMode) => void; look: string; onLook: (key: string, amt?: number) => void; onTaken: (f: PickedMedia) => void; onGallery?: () => void; onClose: () => void; show: (m: string, k?: 'ok' | 'err') => void; live: boolean; /** no looks and no lenses: a paper, a proof, a message (the picture goes on as it is taken) */ plain?: boolean; /** the front camera first, whatever was used last */ selfie?: boolean; /** longest video here, in seconds */ maxSec?: number; /** a frame for a chain: the lens page would lose which chain */ noLenses?: boolean; /** other ways than post, story, clip, words and live */ modes?: SnapMode[];
  /** an unfinished draft on this phone */ offer?: { go: () => void; drop: () => void } | null };
/** On a page of the app. */
export function SnapCamera(p: Props) { const focused = useIsFocused(); useCover(); return <SnapCameraView {...p} focused={focused} />; }
/** The same camera where there is no page around it (components/SnapShotHost.tsx). */
export function SnapCameraView({ navigation, mode, onMode, look, onLook, onTaken, onGallery, onClose, show, live, noLenses, modes, offer, plain, selfie, maxSec, focused }: Props & { focused: boolean }) {
  const { width: W, height: H } = useWindowDimensions(), low = useLowEdge(14), most = useLimit('shortVideoMaxSec', 60), max = maxSec ?? most;
  const [perm, ask] = Cam?.useCameraPermissions?.() ?? [null, async () => null]; const [mic, askMic] = Cam?.useMicrophonePermissions?.() ?? [null, async () => null];
  const ref = useRef<any>(null), prefs = useCameraPrefs(); const [front, setFront] = useState(selfie ?? prefs.front), [flash, setFlash] = useState(false), [timer, setTimer] = useState(0), [count, setCount] = useState(0), [secs, setSecs] = useState<number>(plain && maxSec ? allowedSecs(60, maxSec) : 15), [rec, setRec] = useState(false), [busy, setBusy] = useState(false);
  const clip = mode === 'clip', kind = clip ? 'video' as const : 'photo' as const; const trueOn = useTrueLooks(), looks = useLookList(kind); const mine = useLens30(), lenses = FILM && !clip && !noLenses && !plain ? mine : [];
  const items = useMemo(() => railOf(trueOn && !plain ? looks : [], lenses, $t(K + 'plain', 'Plain')), [trueOn, looks, lenses]); const base = look.split('@')[0] || 'none'; const at = Math.max(0, items.findIndex(i => !i.lens && i.key === base));
  const list = useRef<FlatList<RailItem>>(null), byHand = useRef(false), down = useRef(false), rest = useRef<any>(null), tick = useRef<any>(null), gone = useRef(false);
  useEffect(() => () => { gone.current = true; clearInterval(tick.current); clearTimeout(rest.current); }, []);
  const stopCount = () => { clearInterval(tick.current); tick.current = null; setCount(0); }; useEffect(() => { if (!focused) stopCount(); }, [focused]);      // nothing is taken from the background
  useEffect(() => { if (!byHand.current) list.current?.scrollToOffset({ offset: at * STEP, animated: !reduceMotion() }); byHand.current = false; }, [at, items.length]);
  const pick = (i: number, hand = false) => { const x = items[i]; if (!x) return; if (x.lens) { list.current?.scrollToOffset({ offset: at * STEP, animated: false }); navigation.navigate('FaceTints', { lens: x.key, mode: mode === 'story' ? 'story' : 'post' }); return; } if (x.key !== base) { byHand.current = hand; onLook(x.key, x.amt); } };
  const settled = (x: number) => { clearTimeout(rest.current); rest.current = setTimeout(() => { const i = railAt(x, STEP, items.length); if (items[i]?.lens) list.current?.scrollToOffset({ offset: at * STEP, animated: !reduceMotion() }); else pick(i, true); }, 140); };      // a lens opens only by a tap, not because the row came to rest there
  const [tiles, setTiles] = useState<{ uri: string; cols: number; rows: number } | null>(null); useEffect(() => { if (!lenses.length) return; let on = true; const w = setTimeout(() => { import('../lib/lensPhoto').then(m => m.lensTiles()).then(t => { if (on) setTiles(t); }).catch(() => {}); }, 500); return () => { on = false; clearTimeout(w); }; }, [lenses.length]);

  const failed = () => show($t(K + 'failed', "That didn't work. Try again."), 'err');
  const shoot = async () => {
    if (busy || !ref.current) return;
    try {
      if (!clip) { setBusy(true); const p = await ref.current.takePictureAsync({ quality: 0.85 }); if (p?.uri && !gone.current) onTaken({ uri: p.uri, mime: /^data:image\/png/.test(p.uri) ? 'image/png' : 'image/jpeg', kind: 'image', name: 'photo.jpg', size: 0, width: p.width, height: p.height } as PickedMedia); return; }
      if (!mic?.granted) { const r = await askMic(); if (!r?.granted) return show($t(K + 'need_mic', 'A video needs the microphone. Allow it, or take a photo.'), 'err'); }
      const limit = allowedSecs(secs, max); setRec(true); const from = Date.now(); const v = await ref.current.recordAsync({ maxDuration: limit }); setRec(false);
      const real = Math.min(limit, Math.max(0.1, (Date.now() - from) / 1000)); if (v?.uri && !gone.current) onTaken({ uri: v.uri, mime: 'video/mp4', kind: 'video', name: 'video.mp4', size: 0, durationSec: Math.round(real * 10) / 10 } as PickedMedia);
    } catch { setRec(false); failed(); } finally { if (!gone.current) setBusy(false); }
  };
  const press = () => { if (rec) { ref.current?.stopRecording?.(); return; } if (tick.current) return stopCount(); if (!timer) return void shoot();
    let left = timer; setCount(left); tick.current = setInterval(() => { left -= 1; setCount(left); if (left <= 0) { stopCount(); void shoot(); } }, 1000); };
  const [late, setLate] = useState(false); useEffect(() => { if (perm || !Cam) return; const w = setTimeout(() => setLate(true), 2500); return () => clearTimeout(w); }, [!perm]);      // eslint-disable-line react-hooks/exhaustive-deps
  const waiting = !!Cam && !perm && !late;      // the phone has not answered yet: nothing is asked of people who allowed the camera long ago
  const ok = !!Cam && !!perm?.granted; const NAMES: Record<SnapMode, string> = { story: $t(K + 'story', 'Story'), post: $t(K + 'post', 'Post'), clip: $t(K + 'clip', 'Clip'), words: $t(K + 'words', 'Words'), live: $t(K + 'live', 'Live'), photo: $t(K + 'photo', 'Photo'), mood: $t(K + 'mood', 'Mood'), voice: $t(K + 'voice', 'Voice') };
  const say = rec ? $t(K + 'stop', 'Stop recording') : clip ? $t(K + 'film', 'Record a video') : $t(K + 'take', 'Take a photo');
  const tile = (x: RailItem, i: number) => { const on = i === at, n = x.lens ? LENS30.findIndex(l => l.id === x.key) : -1; return <Pressable onPress={() => (on ? press() : pick(i))} accessibilityRole="button" accessibilityLabel={on ? `${say}. ${x.name}` : x.name} accessibilityState={{ selected: on, busy: on && busy }} style={{ width: STEP, height: 84, alignItems: 'center', justifyContent: 'center' }}>
    <View style={{ width: on ? 66 : 54, height: on ? 66 : 54, borderRadius: 33, overflow: 'hidden', backgroundColor: x.key === 'none' && !x.lens ? '#fff' : '#1D1826' }}>
      {x.lens ? (tiles && n >= 0 ? <Image source={{ uri: tiles.uri }} accessible={false} resizeMode="stretch" style={{ position: 'absolute', width: 54 * tiles.cols, height: 54 * tiles.rows, left: -54 * (n % tiles.cols), top: -54 * Math.floor(n / tiles.cols) }} /> : <View style={{ flex: 1, alignItems: 'center', justifyContent: 'center' }}><Icon name="smile" size={24} color="#fff" /></View>)
        : x.key === 'none' ? null : <Media uri={SAMPLE} hue={24} lens={x.key} h={on ? 66 : 54} radius={33} />}
      {on && (rec || clip) ? <View style={[StyleSheet.absoluteFill, { alignItems: 'center', justifyContent: 'center' }]}><View style={{ width: rec ? 24 : 46, height: rec ? 24 : 46, borderRadius: rec ? 6 : 23, backgroundColor: '#E5484D' }} /></View> : null}
      {on && busy ? <View style={[StyleSheet.absoluteFill, { alignItems: 'center', justifyContent: 'center' }]}><ActivityIndicator color={x.key === 'none' ? '#0E0B14' : '#fff'} /></View> : null}
    </View></Pressable>; };

  return <View style={{ flex: 1, backgroundColor: '#0E0B14' }}>{focused ? <StatusBar style="light" /> : null}
    {ok ? <Cam.CameraView ref={ref} style={StyleSheet.absoluteFill} facing={front ? 'front' : 'back'} mirror={front} flash={flash ? 'on' : 'off'} enableTorch={clip && flash} mode={clip ? 'video' : 'picture'} active={focused} /> : null}
    {ok && base !== 'none' ? <View pointerEvents="none" style={StyleSheet.absoluteFill}><LensOverlay lens={look} /></View> : null}
    {ok && !rec && !plain ? <View style={StyleSheet.absoluteFill}><SwipeLooks kind={kind} value={look || 'none'} onPick={onLook}><View style={{ width: W, height: H }} /></SwipeLooks></View> : null}
    {waiting ? <View accessibilityState={{ busy: true }} style={{ flex: 1 }} /> : !ok ? <View style={{ flex: 1, justifyContent: 'center', padding: S.xl, gap: S.md, paddingBottom: 200 }}>
      <Text accessibilityRole="header" style={{ color: '#fff', fontSize: vfs(22), fontWeight: '800' }}>{!Cam ? $t(K + 'none', 'The camera is not available here') : $t(K + 'ask', 'Take your photo right here')}</Text>
      <Text style={{ color: 'rgba(255,255,255,.85)', fontSize: vfs(15), lineHeight: vfs(22) }}>{!Cam ? $t(K + 'none_why', 'Choose a photo or video from your gallery, or write words.') : $t(K + 'ask_why', 'LoopVib needs your camera for this. Nothing is shared until you press Share.')}</Text>
      {Cam ? <Pressable accessibilityRole="button" onPress={() => { if (perm?.canAskAgain === false && FILM) void Linking.openSettings(); else ask().catch(failed); }} style={{ minHeight: 52, borderRadius: 26, backgroundColor: '#fff', alignItems: 'center', justifyContent: 'center' }}><Text style={{ color: '#0E0B14', fontWeight: '800', fontSize: vfs(16) }}>{perm?.canAskAgain === false && FILM ? $t(K + 'settings', 'Open phone settings') : $t(K + 'allow', 'Allow camera')}</Text></Pressable> : null}
    </View> : null}
    <View pointerEvents="box-none" style={{ position: 'absolute', top: topEdge(14), left: S.md, right: S.md, flexDirection: 'row', justifyContent: 'space-between' }}>
      <RoundBtn icon="close" label={$t(K + 'close', 'Close')} onPress={onClose} />
      {ok && !rec ? <View style={{ gap: S.sm }}>
        <RoundBtn icon="bolt" label={$t(K + 'flash', 'Flash')} on={flash} onPress={() => setFlash(f => !f)} />
        <RoundBtn icon="clock" label={$t(K + 'timer', 'Timer') + (timer ? ` ${timer} s` : '')} on={!!timer} word={timer ? `${timer}s` : undefined} onPress={() => setTimer(t => TIMERS[(TIMERS.indexOf(t as any) + 1) % TIMERS.length])} />
        {clip ? <RoundBtn icon="film" label={`${$t(K + 'length', 'Longest video')} ${allowedSecs(secs, max)} s`} word={`${allowedSecs(secs, max)}`} onPress={() => setSecs(s => { const can = VIDEO_SECS.filter(v => v <= max || v === VIDEO_SECS[0]); return can[(can.indexOf(s as any) + 1) % can.length]; })} /> : null}
      </View> : null}
    </View>
    {offer && !rec ? <View style={{ position: 'absolute', top: topEdge(14) + 60, left: S.md, right: 84, borderRadius: 18, padding: S.md, backgroundColor: 'rgba(14,11,20,.82)', gap: S.sm }}><Text style={{ color: '#fff', fontWeight: '700', fontSize: vfs(15) }}>{$t('app.r187.continue_draft', 'Continue where you left off?')}</Text>
      <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: S.md }}>{([[$t('app.r187.continue', 'Continue'), offer.go], [$t('app.r187.start_fresh', 'Start fresh'), offer.drop]] as const).map(([w, f]) => <Pressable key={w} onPress={f} accessibilityRole="button" style={{ minHeight: 44, justifyContent: 'center' }}><Text style={{ color: '#fff', fontWeight: '800', fontSize: vfs(15), textDecorationLine: 'underline' }}>{w}</Text></Pressable>)}</View></View> : null}
    {count ? <View pointerEvents="none" style={[StyleSheet.absoluteFill, { alignItems: 'center', justifyContent: 'center' }]}><Text accessibilityLiveRegion="assertive" style={{ color: '#fff', fontSize: vfs(96), fontWeight: '900', ...shade }}>{count}</Text></View> : null}
    <View pointerEvents="box-none" style={{ position: 'absolute', left: 0, right: 0, bottom: low, gap: S.xs }}>
      {ok ? <><Text accessibilityLiveRegion="polite" style={{ color: '#fff', textAlign: 'center', fontWeight: '800', fontSize: vfs(15), ...shade }}>{items[at]?.key === 'none' ? (items.length > 1 ? $t(K + 'swipe', 'Swipe for looks') : ' ') : items[at]?.name}</Text>
        <View style={{ height: 84 }}>
          <FlatList ref={list} horizontal data={rec ? items.slice(at, at + 1) : items} keyExtractor={i => (i.lens ? 'l-' : '') + i.key} renderItem={({ item, index }) => tile(item, rec ? at : index)} extraData={[at, busy, rec, clip, tiles, timer, count, focused]} showsHorizontalScrollIndicator={false}
            contentContainerStyle={{ paddingHorizontal: (W - STEP) / 2 }} getItemLayout={(_d, i) => ({ length: STEP, offset: STEP * i, index: i })} snapToInterval={STEP} decelerationRate="fast" initialNumToRender={9} windowSize={5}
            onScrollBeginDrag={() => { byHand.current = down.current = true; clearTimeout(rest.current); }} onScrollEndDrag={e => { down.current = false; settled(e.nativeEvent.contentOffset.x); }} onContentSizeChange={() => { if (!byHand.current && !rec) list.current?.scrollToOffset({ offset: at * STEP, animated: false }); }} onScroll={e => { if (byHand.current && !down.current) settled(e.nativeEvent.contentOffset.x); }} scrollEventThrottle={32} />
          <View pointerEvents="none" style={{ position: 'absolute', alignSelf: 'center', top: 0, width: 84, height: 84, borderRadius: 42, borderWidth: 5, borderColor: '#fff' }}><Ev motionKey="glow.camera_shutter" kind="pop" trigger={rec}><View /></Ev></View>
        </View></> : null}
      {rec ? null : <View style={{ flexDirection: 'row', alignItems: 'center', justifyContent: 'space-between', paddingHorizontal: S.md, marginTop: S.sm }}>
        {onGallery ? <RoundBtn icon="image" label={$t(K + 'gallery', 'Choose from the gallery')} onPress={onGallery} /> : <View style={{ width: 48 }} />}
        <View accessibilityRole="tablist" style={{ flex: 1, flexDirection: 'row', justifyContent: 'center' }}>{(modes ?? snapModes({ live, film: FILM && !!Cam })).filter((_m, _i, all) => all.length > 1).map(m => <Pressable key={m} onPress={() => onMode(m)} accessibilityRole="tab" accessibilityState={{ selected: m === mode }} style={{ minHeight: 48, minWidth: 44, paddingHorizontal: W < 350 ? 3 : 7, alignItems: 'center', justifyContent: 'center' }}>
          <Text style={{ color: '#fff', opacity: m === mode ? 1 : 0.75, fontWeight: m === mode ? '900' : '600', fontSize: vfs(14), ...shade }}>{NAMES[m]}</Text>{m === mode ? <View style={{ width: 5, height: 5, borderRadius: 3, backgroundColor: '#fff', marginTop: 3 }} /> : <View style={{ height: 8 }} />}</Pressable>)}</View>
        {ok ? <RoundBtn icon="loops" label={$t(K + 'turn', 'Turn the camera')} onPress={() => { setFront(f => !f); if (selfie === undefined) prefs.set({ front: !front }); }} /> : <View style={{ width: 48 }} />}
      </View>}
    </View>
  </View>;
}
