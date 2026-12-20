// Pro camera view over the Make camera (features.proCamera, OFF): grid, level, light graph, sound level and, on iPhone, focus that stays where it is.
// Nothing is kept: the light graph looks at a tiny picture and deletes it, the sound is only measured before recording.
import { vfs, vsp } from '../theme/tokens';
import React, { useEffect, useRef, useState } from 'react';
import { Platform, Pressable, StyleSheet, Text, View } from 'react-native';
import { t as $t, useSwitch } from '../lib/config';
import { readPhoto } from '../lib/glBake';
import { isLevel, lightGraph, lightWord, loud, soundWord, tilt } from '../lib/proCamera';
import { Icon } from './Icon';

const K = 'app.components.ProView.'; const ink = { color: '#fff', fontSize: vfs(12), fontWeight: '700' } as const;
let Motion: any = null; try { Motion = Platform.OS === 'web' ? null : require('expo-sensors').DeviceMotion; } catch { /* not in this build */ }
let Au: any = null; try { Au = Platform.OS === 'web' ? null : require('expo-audio'); } catch { /* not in this build */ }
type Light = { bars: number[]; word: 'bright' | 'dark' | 'good' };
export type Pro = ReturnType<typeof useProView>;

export function useProView({ camera, photo, recording, focused }: { camera: React.RefObject<any>; photo: boolean; recording: boolean; focused: boolean }) {
  const allowed = useSwitch('proCamera'); const [want, setWant] = useState(false), [held, setHeld] = useState(false); const [angle, setAngle] = useState<number | null>(null), [light, setLight] = useState<Light | null>(null); const on = allowed && want && focused;
  useEffect(() => { if (!on || !Motion) { setAngle(null); return; } let sub: any; try { Motion.setUpdateInterval(120); sub = Motion.addListener((d: any) => setAngle(tilt(d?.accelerationIncludingGravity))); } catch { /* this phone has no such sensor */ } return () => sub?.remove?.(); }, [on]);
  useEffect(() => { if (!on || !photo || recording) { setLight(null); return; } let live = true; let t: any;
    const look = async () => { try { const p = await camera.current?.takePictureAsync({ quality: 0, shutterSound: false, skipProcessing: true }); if (!p?.uri) return; try { const s = await readPhoto(p.uri, p.width, p.height, 96); if (live) setLight({ bars: lightGraph(s.d), word: lightWord(s.d) }); } finally { try { const { File } = require('expo-file-system'); new File(p.uri).delete(); } catch { /* already gone */ } } } catch { /* busy: the next look works */ } finally { if (live) t = setTimeout(look, 2500); } };
    t = setTimeout(look, 900); return () => { live = false; clearTimeout(t); }; }, [on, photo, recording]);
  return { allowed, want, setWant, on, held, setHeld, angle, light, video: !photo, recording, camera: allowed ? { animateShutter: !on, ...(Platform.OS === 'ios' ? { autofocus: on && held ? 'on' : 'off' } : {}) } : {} };
}
export function ProButton({ pro }: { pro: Pro }) {
  return pro.allowed ? <Pressable onPress={() => pro.setWant(!pro.want)} accessibilityRole="switch" accessibilityState={{ checked: pro.want }} accessibilityLabel={$t(K + 'title', 'Pro view')} hitSlop={10}><Icon name="graph" size={24} color={pro.want ? '#FFD54A' : '#fff'} /></Pressable> : null;
}
/** Measured only while a video is being prepared: the recording itself needs the microphone. */
function Sound() {
  const rec = Au.useAudioRecorder({ ...Au.RecordingPresets.LOW_QUALITY, isMeteringEnabled: true }); const st = Au.useAudioRecorderState(rec, 200); const file = useRef<string | null>(null);
  useEffect(() => { let live = true; (async () => { try { const p = await Au.getRecordingPermissionsAsync(); if (!p?.granted) return; await rec.prepareToRecordAsync(); if (live) { rec.record(); file.current = rec.uri ?? null; } } catch { /* the microphone is in use */ } })();
    return () => { live = false; Promise.resolve(rec.stop()).then(() => { const u = rec.uri ?? file.current; if (u) { const { File } = require('expo-file-system'); new File(u).delete(); } }).catch(() => {}); }; }, []);
  if (!st.isRecording) return null; const v = loud(st.metering), w = soundWord(v);
  return <View style={x.box}><Text style={ink}>{w === 'loud' ? $t(K + 'loud', 'Too loud') : w === 'quiet' ? $t(K + 'quiet', 'Quiet') : $t(K + 'sound_ok', 'Sound is good')}</Text><View style={{ width: 96, height: 6, borderRadius: 3, backgroundColor: 'rgba(255,255,255,0.3)', marginTop: 6 }}><View style={{ width: `${Math.round(v * 100)}%`, height: 6, borderRadius: 3, backgroundColor: w === 'loud' ? '#FF6B6B' : '#fff' }} /></View></View>;
}
export function ProView({ pro, box }: { pro: Pro; box: { x: number; y: number; w: number; h: number } }) {
  if (!pro.on) return null; const line = { position: 'absolute' as const, backgroundColor: 'rgba(255,255,255,0.35)' }, flat = isLevel(pro.angle);
  return <><View pointerEvents="none" style={{ position: 'absolute', left: box.x, top: box.y, width: box.w, height: box.h }}>
      {[1, 2].map(i => <React.Fragment key={i}><View style={[line, { left: (box.w * i) / 3, top: 0, bottom: 0, width: StyleSheet.hairlineWidth * 2 }]} /><View style={[line, { top: (box.h * i) / 3, left: 0, right: 0, height: StyleSheet.hairlineWidth * 2 }]} /></React.Fragment>)}
      {pro.angle !== null ? <View style={{ position: 'absolute', top: box.h / 2 - 1, left: box.w / 2 - 60, width: 120, height: 2, borderRadius: 1, backgroundColor: flat ? '#FFD54A' : '#fff', transform: [{ rotate: `${-pro.angle}deg` }] }} /> : null}</View>
    <View style={{ position: 'absolute', left: 16, top: 92, gap: 8 }}>
      {pro.angle !== null ? <View pointerEvents="none" style={x.box}><Text style={ink}>{flat ? $t(K + 'level', 'Straight') : `${Math.abs(pro.angle)}°`}</Text></View> : null}
      {pro.light ? <View pointerEvents="none" style={x.box} accessible accessibilityLabel={$t(K + 'graph', 'Light, from dark to bright')}><View style={{ flexDirection: 'row', alignItems: 'flex-end', height: 34, gap: 1 }}>{pro.light.bars.map((v, i) => <View key={i} style={{ width: 2, height: Math.max(1, v * 34), backgroundColor: '#fff' }} />)}</View>
        <Text style={[ink, { marginTop: 4 }]}>{pro.light.word === 'bright' ? $t(K + 'bright', 'Too bright') : pro.light.word === 'dark' ? $t(K + 'dark', 'Too dark') : $t(K + 'light_ok', 'Light is good')}</Text></View> : null}
      {pro.video && !pro.recording && Au ? <Sound /> : null}
      {Platform.OS === 'ios' ? <Pressable onPress={() => pro.setHeld(!pro.held)} accessibilityRole="switch" accessibilityState={{ checked: pro.held }} style={x.box}><Text style={[ink, pro.held && { color: '#FFD54A' }]}>{pro.held ? $t(K + 'held', 'Focus is held') : $t(K + 'hold', 'Hold the focus')}</Text></Pressable> : null}</View></>;
}
const x = { box: { backgroundColor: 'rgba(0,0,0,0.5)', borderRadius: 10, paddingHorizontal: vsp(10), paddingVertical: vsp(7), alignSelf: 'flex-start' } } as const;
