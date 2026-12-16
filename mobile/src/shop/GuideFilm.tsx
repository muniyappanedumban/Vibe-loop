// A short drawn film: one scene after another with the words under it (drawings: guideArt.ts). No video file. The phone's own voice can read it aloud.
// Still pictures with Reduce Motion, on a slow phone and while saving data: then nothing moves and nothing goes on by itself.
import React, { useEffect, useRef, useState } from 'react';
import { Animated, AppState, Easing, Pressable, Text, View, useWindowDimensions } from 'react-native';
import { SvgXml } from 'react-native-svg';
import * as Speech from 'expo-speech';
import { useIsFocused } from '@react-navigation/native';
import { Btn } from '../components/UI';
import { t as $t, useConfig } from '../lib/config';
import { lowEndNow } from '../lib/deviceClass';
import { useStillFor } from '../lib/motion';
import { useVibeLite } from '../lib/vibeLite';
import { DUR, EASE } from '../theme/motionTokens';
import { C, R, S, T } from '../theme/tokens';
import { sceneOf, xmlOf, type Layer } from './guideArt';
import { sceneMs, voiceOf, type Guide } from './guideRules';

const K = 'app.shop.guide.', LOOPS = ['ring', 'bob', 'ride', 'shake'];
const ND = true;

function Thing({ d, at, k, still }: { d: Layer; at: number; k: number; still: boolean }) {
  const v = useRef(new Animated.Value(still ? 1 : 0)).current, w = useRef(new Animated.Value(0)).current;
  useEffect(() => {
    if (still) { v.setValue(1); w.setValue(0); return; }
    const a = Animated.timing(v, { toValue: 1, duration: DUR.wobble, delay: DUR.flick + at * DUR.settle, easing: EASE.back, useNativeDriver: ND }); a.start();
    const b = LOOPS.includes(d.move) ? Animated.loop(Animated.sequence([1, -1, 0].map(toValue => Animated.timing(w, { toValue, duration: d.move === 'bob' ? DUR.gentle : DUR.quick, easing: EASE.inOut, useNativeDriver: ND })))) : null; b?.start();
    return () => { a.stop(); b?.stop(); };
  }, [still]);
  const size = 100 * d.size * k, go = (from: number) => v.interpolate({ inputRange: [0, 1], outputRange: [from * k, 0] }), sway = (n: number) => w.interpolate({ inputRange: [-1, 1], outputRange: [-n * k, n * k] }), turn = (n: number) => w.interpolate({ inputRange: [-1, 1], outputRange: [`${-n}deg`, `${n}deg`] });
  const start: any[] = d.move === 'drop' ? [{ translateY: go(-70) }] : d.move === 'rise' ? [{ translateY: go(60) }] : d.move === 'slide' || d.move === 'ride' ? [{ translateX: go(-80) }] : [{ scale: v }];
  const keeps: any[] = d.move === 'ring' ? [{ rotate: turn(11) }] : d.move === 'bob' ? [{ translateY: sway(5) }] : d.move === 'ride' ? [{ translateY: sway(2) }] : d.move === 'shake' ? [{ translateX: sway(3) }] : [];
  return <Animated.View style={{ position: 'absolute', left: d.x * k, top: d.y * k, width: size, height: size, opacity: v.interpolate({ inputRange: [0, 0.4, 1], outputRange: [0, 1, 1] }), transform: [...start, ...keeps] }}><SvgXml xml={xmlOf(d.name)} width={size} height={size} /></Animated.View>;
}

/** How far the scene is: a bar that fills. */
function Bar({ state, ms, still }: { state: 'done' | 'now' | 'next' | 'held'; ms: number; still: boolean }) {
  const v = useRef(new Animated.Value(0)).current; const [w, setW] = useState(0);
  useEffect(() => { if (state !== 'now' || still) { v.setValue(state === 'done' || (still && state !== 'next') ? 1 : 0); return; } v.setValue(0); const a = Animated.timing(v, { toValue: 1, duration: ms, easing: Easing.linear, useNativeDriver: ND }); a.start(); return () => a.stop(); }, [state, still, ms]);
  return <View onLayout={e => setW(e.nativeEvent.layout.width)} style={{ flex: 1, height: 5, borderRadius: 3, backgroundColor: C.line, overflow: 'hidden' }}>{w ? <Animated.View style={{ height: 5, width: w, backgroundColor: C.violet, transform: [{ translateX: v.interpolate({ inputRange: [0, 1], outputRange: [-w, 0] }) }] }} /> : null}</View>;
}

/** `held`: it must be seen to the end, so Next opens when a scene was shown. onEnd: the last scene is over. */
export function GuideFilm({ g, held, onEnd }: { g: Guide; held: boolean; onEnd: () => void }) {
  const cfg = useConfig(s => s.cfg), less = useStillFor('shopGuides'), lite = useVibeLite(s => s.on), still = less || lite || lowEndNow(cfg), focused = useIsFocused();
  const [i, setI] = useState(0), [far, setFar] = useState(0), [play, setPlay] = useState(true), [voice, setVoice] = useState(false), [back, setBack] = useState(AppState.currentState === 'background');
  const n = g.scenes.length, s = g.scenes[i], ms = sceneMs(g, i), on = play && focused && !back && !still, width = Math.min(useWindowDimensions().width - 2 * S.lg, 440), k = width / 250;
  const end = useRef(onEnd); end.current = onEnd;
  const next = () => { setFar(f => Math.max(f, i + 1)); if (i + 1 < n) setI(i + 1); else { Speech.stop(); end.current(); } };
  useEffect(() => { const a = AppState.addEventListener('change', x => setBack(x !== 'active')); return () => { a.remove(); Speech.stop(); }; }, []);
  useEffect(() => {
    if (!s || !focused || back) { Speech.stop(); return; }
    let time = false, said = !voice, live = true; const go = () => { if (live && on && time && said) next(); };
    if (voice && (play || still)) Speech.speak(s.words, { language: voiceOf(g.lang), onDone: () => { said = true; go(); }, onError: () => { said = true; go(); } });
    const a = setTimeout(() => { time = true; go(); }, ms), b = setTimeout(() => { said = true; go(); }, ms + 12000);      // a voice that never answers doesn't hold the film
    return () => { live = false; clearTimeout(a); clearTimeout(b); Speech.stop(); };
  }, [i, on, voice, focused, back]);
  if (!s) return null;
  const pic = sceneOf(g.scene, i, s.kind), tag = s.kind === 'do' ? $t(K + 'do', 'Do this') : s.kind === 'not' ? $t(K + 'not', 'Not this') : ''; const mayNext = !held || still || i < far;
  return <View style={{ alignItems: 'center' }}>
    <View style={{ flexDirection: 'row', gap: 4, width, marginBottom: S.md }} accessibilityLabel={$t(K + 'scene_of', 'Scene {a} of {b}').replace('{a}', String(i + 1)).replace('{b}', String(n))}>{g.scenes.map((_, x) => <Bar key={x} state={x < i ? 'done' : x === i ? (on || still ? 'now' : 'held') : 'next'} ms={sceneMs(g, x)} still={still} />)}</View>
    <View style={{ width, height: width, borderRadius: R.lg, overflow: 'hidden', backgroundColor: pic.bg }} accessible accessibilityRole="image" accessibilityLabel={[tag, s.words].filter(Boolean).join('. ')}>{pic.layers.map((d, x) => <Thing key={`${i}.${x}`} d={d} at={x} k={k} still={still} />)}</View>
    <View style={{ width, minHeight: 104, paddingTop: S.md }} accessibilityLiveRegion="polite">{tag ? <Text style={[T.h3, { color: s.kind === 'not' ? C.danger : C.violet, marginBottom: 2 }]}>{tag}</Text> : null}<Text style={[T.h3, { fontWeight: '600', lineHeight: 26 }]}>{s.words}</Text></View>
    <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: S.sm, width, marginTop: S.md }}>
      {i > 0 ? <Btn small kind="ghost" icon="back" title={$t(K + 'back', 'Back')} onPress={() => setI(i - 1)} /> : null}
      {!still ? <Btn small kind="ghost" icon={play ? 'pause' : 'play'} title={play ? $t(K + 'stop', 'Stop') : $t(K + 'play', 'Play')} onPress={() => setPlay(!play)} /> : null}
      <Btn small kind="ghost" icon="mic" title={voice ? $t(K + 'quiet', 'Read aloud: on') : $t(K + 'aloud', 'Read aloud')} onPress={() => setVoice(!voice)} />
    </View>
    <View style={{ width, marginTop: S.md }}><Btn title={i + 1 < n ? $t(K + 'next', 'Next') : $t(K + 'end', 'Finish')} disabled={!mayNext} onPress={next} />
    </View>
  </View>;
}

/** The first picture of a film, small, for a list. */
export function GuidePicture({ g, size = 64 }: { g: Guide; size?: number }) {
  const p = sceneOf(g.scene, 0, 'say'), k = size / 250;
  return <View accessibilityElementsHidden importantForAccessibility="no-hide-descendants" style={{ width: size, height: size, borderRadius: R.md, overflow: 'hidden', backgroundColor: p.bg }}>{p.layers.map((d, x) => <View key={x} style={{ position: 'absolute', left: d.x * k, top: d.y * k }}><SvgXml xml={xmlOf(d.name)} width={100 * d.size * k} height={100 * d.size * k} /></View>)}</View>;
}
