/* R171 Make camera (owner approved the redesign, 5 Dec; tab vibeloop6). features.makeCamera, strict OFF.
   Front/rear, flash, timer 3/10 s, zoom, a 9:16 / 4:5 / 1:1 guide, photo or video 15/30/60 s (never past the admin's
   limits.shortVideoMaxSec). What you take goes back to Make (route param `captured`), into the same media tray as the Gallery.
   The looks carousel is tab vibeloop5's ONE filter catalog (features.filterCatalog): drawn live with LensOverlay, the pick goes back as `lens`.
   Reduce Motion: no animation here. Needs a development build (expo-camera). */
import { useLowEdge } from '../lib/lowEdge';
import { topEdge } from '../lib/topEdge';
import { vfs } from '../theme/tokens';
import { Ev } from '../lib/motionEvent';
import React, { useEffect, useRef, useState } from 'react';
import { Platform, Pressable, StyleSheet, Text, View, useWindowDimensions } from 'react-native';
import { useIsFocused } from '@react-navigation/native';
import { t as $t, useConfig, useLimit } from '../lib/config';
import { ASPECTS, TIMERS, VIDEO_SECS, ZOOMS, allowedSecs, guide, makeCameraOn, type Aspect } from '../lib/makeCamera';
import { Btn, Chip, Header, Screen } from '../components/UI';
import { Icon } from '../components/Icon';
import { LightStatusBar } from '../components/LightStatusBar';
import { LooksCarousel } from '../components/LooksCarousel';
import { LensOverlay } from '../components/Lens';
import { LookPicker, SwipeLooks } from '../components/LookPicker';
import { useTrueLooks } from '../components/TrueLook';
import { ScriptOnScreen } from '../components/ScriptOnScreen';
import { ProButton, ProView, useProView } from '../components/ProView';
import { S, T } from '../theme/tokens';

const Cam: any = Platform.OS === 'web' ? null : (() => { try { return require('expo-camera'); } catch { return null; } })();

import { cameraModesOn, DESTS, shotKind, routeFor, type Dest } from '../lib/cameraModes';
import { useCameraPrefs } from '../lib/cameraPrefs';

export function MakeCamera({ navigation }: any) {
  const low = useLowEdge(36);
  const on = useConfig(s => makeCameraOn(s.cfg.features)); const focused = useIsFocused(); const { width, height } = useWindowDimensions();
  const max = useLimit('shortVideoMaxSec', 60);
  const [perm, ask] = Cam?.useCameraPermissions?.() ?? [null, async () => null];
  const [mic, askMic] = Cam?.useMicrophonePermissions?.() ?? [null, async () => null];
  const ref = useRef<any>(null);
  const modesOn = useConfig(s => cameraModesOn(s.cfg.features)); const prefs = useCameraPrefs(); const [dest, setDest] = useState<Dest>('post'); const [setOpen, setSetOpen] = useState(false);   // round D (features.cameraModes, OFF)
  const [facing, setFacing] = useState<'front' | 'back'>(modesOn && prefs.front ? 'front' : 'back'); const [flash, setFlash] = useState<'off' | 'on'>('off');
  const [zoom, setZoom] = useState<number>(0); const [timer, setTimer] = useState<number>(0); const [aspect, setAspect] = useState<Aspect>('9:16');
  const [mode, setMode] = useState<'photo' | 'video'>('photo'); const [secs, setSecs] = useState<number>(15);
  const trueOn = useTrueLooks(); const [look, setLook] = useState<string | null>(null); const [peek, setPeek] = useState(false); const [count, setCount] = useState(0); const [recording, setRecording] = useState(false); const [err, setErr] = useState<string | null>(null);
  const pro = useProView({ camera: ref, photo: mode === 'photo', recording, focused });      // features.proCamera
  const tick = useRef<any>(null); const started = useRef(0);
  const stopCount = () => { clearInterval(tick.current); tick.current = null; setCount(0); };
  useEffect(() => () => clearInterval(tick.current), []);
  useEffect(() => { if (!focused) stopCount(); }, [focused]);   // leaving the screen cancels a countdown: nothing is taken from the background
  if (!on) return <Screen><Header title={$t("app.screens.MakeCamera.title", "Camera")} /><Text style={T.small}>{$t("app.screens.MakeCamera.off", "This camera isn't available right now.")}</Text></Screen>;
  if (!Cam) return <Screen><Header title={$t("app.screens.MakeCamera.title", "Camera")} /><Text style={T.small}>{$t("app.screens.MakeCamera.no_camera", "The camera isn't available in this version of the app.")}</Text></Screen>;
  if (!perm?.granted) return <Screen><Header title={$t("app.screens.MakeCamera.title", "Camera")} />
    <Text style={T.body}>{$t("app.screens.MakeCamera.why", "Make uses your camera for photos and short videos. Nothing is shared until you post.")}</Text>
    <Btn title={$t("app.screens.MakeCamera.allow", "Allow camera")} onPress={() => { ask().catch(() => {}); }} style={{ marginTop: S.md }} /></Screen>;
  const back = (f: { uri: string; mime: string; kind: 'image' | 'video'; name: string; width?: number; height?: number; durationSec?: number }) => navigation.navigate('Main', { screen: 'Create', params: { captured: [{ ...f, size: 0, aspect }], ...(look ? { lens: look } : {}), ...(modesOn ? { mode: dest === 'story' ? 'story' : 'post' } : {}) } }, { pop: true });   // Make is a tab inside Main; pop: back to the Make that is open, with its words kept
  const shoot = async () => {
    setErr(null);
    try {
      if (mode === 'photo') {
        const p = await ref.current?.takePictureAsync({ quality: 0.85 });
        if (p?.uri) back({ uri: p.uri, mime: 'image/jpeg', kind: 'image', name: 'photo.jpg', width: p.width, height: p.height });
      } else {
        if (!mic?.granted) { const r = await askMic(); if (!r?.granted) return setErr($t("app.screens.MakeCamera.need_mic", "A video needs the microphone. Allow it, or take a photo.")); }
        const limit = allowedSecs(secs, max); setRecording(true); started.current = Date.now();
        const v = await ref.current?.recordAsync({ maxDuration: limit });
        setRecording(false);
        const real = Math.min(limit, Math.max(0.1, (Date.now() - started.current) / 1000));   // how long it really is, not the cap
        if (v?.uri) back({ uri: v.uri, mime: 'video/mp4', kind: 'video', name: 'video.mp4', durationSec: Math.round(real * 10) / 10 });
      }
    } catch (e: any) { setRecording(false); setErr(e?.message ?? $t("app.screens.MakeCamera.failed", "That didn't work. Try again.")); }
  };
  const press = () => {
    if (recording) { ref.current?.stopRecording?.(); return; }
    if (tick.current) return stopCount();          // a press during the countdown cancels it
    if (!timer) return void shoot();
    let left = timer; setCount(left);
    tick.current = setInterval(() => {               // counted in a plain variable: shoot() runs once, outside any state updater
      left -= 1; setCount(left);
      if (left <= 0) { clearInterval(tick.current); tick.current = null; void shoot(); }
    }, 1000);
  };
  const g = guide(width, height, aspect);
  const bar = { position: 'absolute' as const, backgroundColor: 'rgba(0,0,0,0.55)' };
  return <View style={{ flex: 1, backgroundColor: '#000' }}>
    <LightStatusBar />
    <Cam.CameraView ref={ref} style={StyleSheet.absoluteFill} facing={facing} flash={flash} enableTorch={mode === 'video' && flash === 'on'} zoom={zoom} mode={mode === 'video' ? 'video' : 'picture'} active={focused} {...pro.camera} />
    {look && !peek ? <View pointerEvents="none" style={StyleSheet.absoluteFill}><LensOverlay lens={look} /></View> : null}
    {trueOn && !recording ? <View style={StyleSheet.absoluteFill}><SwipeLooks kind={mode} value={look ?? 'none'} onPick={k => setLook(k === 'none' ? null : k)}><View style={{ width: '100%', height: '100%' }} /></SwipeLooks></View> : null}
    {look && !recording ? <Pressable accessibilityRole="button" accessibilityLabel={$t('app.screens.MakeCamera.compare', 'Hold to see without the look')} onPressIn={() => setPeek(true)} onPressOut={() => setPeek(false)}
      style={{ position: 'absolute', right: 16, top: '45%', minWidth: 44, minHeight: 44, borderRadius: 22, backgroundColor: 'rgba(0,0,0,0.45)', alignItems: 'center', justifyContent: 'center' }}><Icon name="eye" size={22} color="#fff" /></Pressable> : null}
    <ProView pro={pro} box={g} />
    {/* what the crop keeps: shaded bars outside the chosen shape */}
    <View pointerEvents="none" style={[bar, { left: 0, right: 0, top: 0, height: g.y }]} /><View pointerEvents="none" style={[bar, { left: 0, right: 0, top: g.y + g.h, bottom: 0 }]} />
    <View pointerEvents="none" style={[bar, { left: 0, top: g.y, width: g.x, height: g.h }]} /><View pointerEvents="none" style={[bar, { right: 0, top: g.y, width: g.x, height: g.h }]} />
    <View style={{ position: 'absolute', top: topEdge(50), left: 16, right: 16, flexDirection: modesOn && !prefs.toolsLeft ? 'row-reverse' : 'row', alignItems: 'center', gap: S.sm }}>
      <Pressable onPress={() => navigation.goBack()} accessibilityRole="button" accessibilityLabel={$t("app.screens.MakeCamera.close", "Close camera")} hitSlop={10}><Icon name="close" size={26} color="#fff" /></Pressable>
      <View style={{ flex: 1 }} /><ProButton pro={pro} />
      <Pressable onPress={() => setFlash(f => (f === 'off' ? 'on' : 'off'))} accessibilityRole="switch" accessibilityState={{ checked: flash === 'on' }} accessibilityLabel={$t("app.screens.MakeCamera.flash", "Flash")} hitSlop={10}><Icon name="bolt" size={24} color={flash === 'on' ? '#FFD54A' : '#fff'} /></Pressable>
      <Pressable onPress={() => setTimer(t => TIMERS[(TIMERS.indexOf(t as any) + 1) % TIMERS.length])} accessibilityRole="button" accessibilityLabel={$t("app.screens.MakeCamera.timer", "Timer") + (timer ? ` ${timer}s` : '')} hitSlop={{ top: 10, bottom: 10, left: 12, right: 12 }}>
        <Text style={{ color: '#fff', fontWeight: '800' }}>{timer ? `${timer}s` : $t("app.screens.MakeCamera.timer", "Timer")}</Text></Pressable>
      <Pressable onPress={() => setZoom(z => ZOOMS[(ZOOMS.indexOf(z as any) + 1) % ZOOMS.length])} accessibilityRole="button" accessibilityLabel={$t("app.screens.MakeCamera.zoom", "Zoom")} hitSlop={{ top: 10, bottom: 10, left: 12, right: 12 }}>
        <Text style={{ color: '#fff', fontWeight: '800' }}>{`${1 + zoom * 4}x`}</Text></Pressable>
      <Pressable onPress={() => setFacing(f => (f === 'back' ? 'front' : 'back'))} accessibilityRole="button" accessibilityLabel={$t("app.screens.MakeCamera.flip", "Switch camera")} hitSlop={10}><Icon name="redo" size={24} color="#fff" /></Pressable>
    </View>
    {mode === 'video' ? <ScriptOnScreen recording={recording} secs={allowedSecs(secs, max)} top={92} /> : null}
    {count ? <View pointerEvents="none" style={[StyleSheet.absoluteFill, { alignItems: 'center', justifyContent: 'center' }]}><Text style={{ color: '#fff', fontSize: vfs(96), fontWeight: '900' }}>{count}</Text></View> : null}
    <View style={{ position: 'absolute', left: 0, right: 0, bottom: low, alignItems: 'center', gap: S.md }}>
      {err ? <Text accessibilityRole="alert" style={{ color: '#fff', backgroundColor: 'rgba(200,0,0,0.7)', paddingHorizontal: S.sm, paddingVertical: S.xs, borderRadius: 8 }}>{err}</Text> : null}
      <View style={{ flexDirection: 'row', gap: S.sm, alignItems: 'center' }}><Text style={{ color: '#fff', fontSize: vfs(12) }}>{$t("app.screens.MakeCamera.guide", "Guide")}</Text>{(Object.keys(ASPECTS) as Aspect[]).map(a => <Chip key={a} label={a} active={aspect === a} onPress={() => setAspect(a)} />)}</View>
      {mode === 'video' ? <View style={{ flexDirection: 'row', gap: S.sm }}>{VIDEO_SECS.filter(s => s <= max || s === VIDEO_SECS[0]).map(s => <Chip key={s} label={`${s}s`} active={secs === s} onPress={() => setSecs(s)} />)}</View> : null}
      {recording ? null : trueOn ? <LookPicker dark kind={mode} value={look ?? 'none'} onPick={k => setLook(k === 'none' ? null : k)} /> : <LooksCarousel kind={mode} value={look} onPick={setLook} />}
      <Pressable onPress={press} accessibilityRole="button" accessibilityLabel={recording ? $t("app.screens.MakeCamera.stop", "Stop recording") : mode === 'photo' ? $t("app.screens.MakeCamera.take", "Take photo") : $t("app.screens.MakeCamera.record", "Record video")}
        style={{ width: 78, height: 78, borderRadius: 39, borderWidth: 5, borderColor: '#fff', alignItems: 'center', justifyContent: 'center' }}>
        <Ev motionKey="glow.camera_shutter" kind="pop" trigger={recording}><View style={{ width: recording ? 28 : 60, height: recording ? 28 : 60, borderRadius: recording ? 6 : 30, backgroundColor: mode === 'video' ? '#E5484D' : '#fff' }} /></Ev>
      </Pressable>
      <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: S.sm }}>
        <Chip label={$t("app.screens.MakeCamera.photo", "Photo")} active={mode === 'photo'} onPress={() => !recording && setMode('photo')} />
        <Chip label={$t("app.screens.MakeCamera.video", "Video")} active={mode === 'video'} onPress={() => !recording && setMode('video')} />
      </View>
      {modesOn && !recording ? <View style={{ flexDirection: 'row', gap: S.sm }} accessibilityRole="tablist">{DESTS.map(d => <Chip key={d} label={$t(`app.screens.MakeCamera.dest_${d}`, { post: 'Post', story: 'Story', clip: 'Clip', live: 'Live' }[d])} active={dest === d}
        onPress={() => { if (d === 'live') { const r = routeFor('live'); navigation.navigate(r.route, r.params); return; } setDest(d); setMode(shotKind(d, mode)); }} />)}
        <Chip label={$t('app.screens.MakeCamera.settings', 'Settings')} active={setOpen} onPress={() => setSetOpen(x => !x)} /></View> : null}
      {modesOn && setOpen ? <View style={{ flexDirection: 'row', gap: S.sm, flexWrap: 'wrap', justifyContent: 'center' }}>
        <Chip label={$t('app.screens.MakeCamera.front_first', 'Open on front camera')} active={prefs.front} onPress={() => prefs.set({ front: !prefs.front })} />
        <Chip label={prefs.toolsLeft ? $t('app.screens.MakeCamera.tools_left', 'Tools on the left') : $t('app.screens.MakeCamera.tools_right', 'Tools on the right')} active onPress={() => prefs.set({ toolsLeft: !prefs.toolsLeft })} /></View> : null}
    </View>
  </View>;
}
