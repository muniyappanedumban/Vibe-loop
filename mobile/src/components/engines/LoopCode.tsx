// Loop code (features.loopCode, OFF; needs friendCode): my one-time friend code as a round picture, and a reader for a friend's. The camera's photos are read on this phone and thrown away; only the code they hold is sent.
import React, { useEffect, useRef, useState } from 'react';
import { Animated, Easing, Text, View, useWindowDimensions } from 'react-native';
import { CameraView, useCameraPermissions } from 'expo-camera';
import Svg, { Circle, Path } from 'react-native-svg';
import { chat } from '../../chat/useChat';
import { call } from '../../lib/api';
import { buzz } from '../../lib/comfort';
import { t as $t } from '../../lib/config';
import { friendCodeReady, showFriendCode } from '../../lib/friendCode';
import { readPhoto } from '../../lib/glBake';
import { DISC, DOT, LINE, TINTS, codeBits, codePath, dotOf, greyOf, readLoop } from '../../lib/loopCode';
import { useEngineRun } from '../../lib/engineRun';
import { useScreenFocused } from '../../lib/oneSound';
import { useEngineValues } from '../../lib/socialEngines';
import { C, S, T, vfs } from '../../theme/tokens';
import { Avatar, Btn } from '../UI';
import { Floaters, type FloatRef } from './Floaters';
import { DUR } from '../../theme/motionTokens';
const K = 'app.components.engines.LoopCode.';
/** The code itself. It is upright: the small dot is the top. */
export function LoopArt({ code, size, who }: { code: string; size: number; who: { name: string; hue: number; avatar?: string | null } }) {
  const { codeTint } = useEngineValues('loopCode'); const [ground, ink] = TINTS[codeTint] ?? TINTS.Coral; const k = size / 260, face = 58 * k;
  return <View accessible accessibilityRole="image" accessibilityLabel={$t(K + 'mine', 'Your Loop code: {code}').replace('{code}', showFriendCode(code))} style={{ width: size, height: size, borderRadius: 26 * k, overflow: 'hidden', backgroundColor: ground, alignItems: 'center', justifyContent: 'center' }}>
    <Svg width={size} height={size} viewBox="-130 -130 260 260" style={{ position: 'absolute' }}>{[118, 144].map(r => <Circle key={r} r={r} fill="none" stroke={codeTint === 'Ink' ? 'rgba(28,19,48,.08)' : 'rgba(255,255,255,.16)'} strokeWidth={2} />)}<Circle r={DISC} fill="#fff" /><Path d={codePath(codeBits(code))} stroke={ink} strokeWidth={LINE} strokeLinecap="round" fill="none" /><Circle cx={0} cy={-DOT} r={3.6} fill={dotOf(codeTint)} /></Svg>
    <Avatar name={who.name} hue={who.hue} uri={who.avatar ?? undefined} size={face} /></View>;
}
/** Reads a friend's code with the camera and adds them. */
export function LoopScan({ navigation }: any) {
  const { codeCover } = useEngineValues('loopCode'); const win = useWindowDimensions(); const [perm, ask] = useCameraPermissions(); const here = useScreenFocused(); const { still, save } = useEngineRun('loopCode'); const cam = useRef<CameraView>(null), fly = useRef<FloatRef>(null);
  const [ready, setReady] = useState(false); const [got, setGot] = useState<string | null>(null); const [state, setState] = useState<'look' | 'ask' | 'adding' | 'done'>('look'); const [err, setErr] = useState<string | null>(null); const [slow, setSlow] = useState(false); const line = useRef(new Animated.Value(0)).current; const size = Math.min(win.width - S.lg * 2, 360); const scan = here && state === 'look' && ready;
  useEffect(() => { if (!scan) return; let live = true; const t0 = Date.now(); (async () => { while (live) { try { const p = await cam.current?.takePictureAsync({ quality: 0.5, skipProcessing: true, shutterSound: false }); if (!live) return; if (p) { const x = await readPhoto(p.uri, p.width, p.height, 420); import('expo-file-system/legacy').then((F: any) => F.deleteAsync(p.uri, { idempotent: true })).catch(() => {}); if (!live) return; const s = readLoop(greyOf(x.d, x.w, x.h), x.w, x.h, codeCover / 100); if (s && friendCodeReady(s)) { buzz(); setGot(s); setErr(null); setState('ask'); return; } } } catch { /* one photo that failed: the next one comes */ } if (live && Date.now() - t0 > 14_000) setSlow(true); await new Promise(r => setTimeout(r, 450)); } })(); return () => { live = false; }; }, [scan, codeCover]);
  useEffect(() => { if (!scan || still || save) return; const a = Animated.loop(Animated.sequence([Animated.timing(line, { toValue: 1, duration: DUR.story, easing: Easing.inOut(Easing.sin), useNativeDriver: true }), Animated.timing(line, { toValue: 0, duration: DUR.story, easing: Easing.inOut(Easing.sin), useNativeDriver: true })])); a.start(); return () => a.stop(); }, [scan, still, save, line]);
  // nobody is added by a code that only came into view: the person says yes first
  const add = async () => { if (!got) return; setState('adding'); setErr(null); try { await call('POST', '/friend-code/use', { code: got }); setState('done'); fly.current?.add(size / 2, size / 2, { n: 24, size: 22, up: 190, side: 150 }); chat.loadFriends(); } catch (e: any) { setErr(e?.message ?? $t(K + 'failed', 'That didn’t work. Try again.')); setState('ask'); } }; const again = () => { setGot(null); setErr(null); setSlow(false); setState('look'); };
  if (!perm?.granted) return <View style={{ gap: S.md }}><Text style={T.body}>{$t(K + 'why', 'The camera looks for a friend’s Loop code. Its photos are read on this phone and thrown away.')}</Text><Btn icon="camera" title={$t(K + 'allow', 'Allow the camera')} onPress={() => { ask().catch(() => {}); }} /></View>;
  return <View style={{ gap: S.md }}><View style={{ alignSelf: 'center', width: size, height: size, borderRadius: 26, overflow: 'hidden', backgroundColor: '#1C1330' }}>{here && state === 'look' ? <CameraView ref={cam} facing="back" animateShutter={false} style={{ flex: 1 }} onCameraReady={() => setReady(true)} /> : null}
    <View pointerEvents="none" style={{ position: 'absolute', left: size * 0.08, top: size * 0.08, width: size * 0.84, height: size * 0.84, borderRadius: size * 0.42, borderWidth: 3, borderColor: state === 'look' ? 'rgba(255,255,255,.8)' : '#12C77A', overflow: 'hidden', alignItems: 'center', justifyContent: 'center' }}>{scan && !still && !save ? <Animated.View style={{ position: 'absolute', left: 0, right: 0, top: 0, height: 3, backgroundColor: '#12C77A', transform: [{ translateY: line.interpolate({ inputRange: [0, 1], outputRange: [0, size * 0.84] }) }] }} /> : null}
      {got ? <Text style={{ color: '#fff', fontWeight: '900', fontSize: vfs(28), letterSpacing: 3 }}>{showFriendCode(got)}</Text> : null}</View><Floaters ref={fly} engine="loopCode" most={24} /></View>
    <Text accessibilityLiveRegion="polite" style={[T.body, { textAlign: 'center', fontWeight: '700' }]}>{state === 'done' ? $t('app.chat.FriendCode.added', 'You are now friends') : state !== 'look' ? $t(K + 'found', 'Found {code}').replace('{code}', showFriendCode(got ?? '')) : slow ? $t(K + 'covered', 'Can’t read it yet. Fill the circle with the code, and keep it out of glare.') : $t(K + 'hold', 'Hold a friend’s Loop code in the circle')}</Text>{err ? <Text accessibilityLiveRegion="polite" style={[T.small, { color: C.danger, textAlign: 'center' }]}>{err}</Text> : null}
    {state === 'ask' || state === 'adding' ? <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: S.sm }}><Btn style={{ flexGrow: 1 }} kind="ghost" title={$t(K + 'again', 'Scan again')} onPress={again} /><Btn style={{ flexGrow: 1 }} title={$t('app.chat.FriendCode.add', 'Add friend')} disabled={state === 'adding'} onPress={add} /></View> : null}
    {state === 'done' ? <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: S.sm }}><Btn style={{ flexGrow: 1 }} kind="ghost" title={$t(K + 'again', 'Scan again')} onPress={again} /><Btn style={{ flexGrow: 1 }} title={$t(K + 'ready', 'Done')} onPress={() => navigation.goBack()} /></View> : null}
    <Text style={[T.small, { textAlign: 'center' }]}>{$t(K + 'once', 'A Loop code is a friend code: it adds one friend, once, within 24 hours. Only LoopVib reads it.')}</Text></View>;
}
