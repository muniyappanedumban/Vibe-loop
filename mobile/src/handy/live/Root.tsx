// The box around every page (Handy answers, all OFF; then it is an ordinary box). The page slides down so that its top comes within reach of the thumb
// (set-within-thumb-reach). When taps often miss, bigger letters and the big buttons are offered (family-shaky-finger-help): only how far a tap missed is looked at,
// in memory, never where or on what. And the look follows the sun of the person's town when the app comes back (set-dark-at-dusk).
import React, { useEffect, useRef, useState } from 'react';
import { Animated, AppState, Platform, Pressable, View, useWindowDimensions, type GestureResponderEvent } from 'react-native';
import AsyncStorage from '@react-native-async-storage/async-storage';
import { useSafeAreaInsets } from 'react-native-safe-area-context';
import { t as $t, useSwitch } from '../../lib/config';
import { quiet, useRoute } from '../../lib/guard';
import { useReduceMotion } from '../../lib/motion';
import { useElder } from '../../lib/elder';
import { a11yPrefs, duskAt, redressForDusk, setA11y, setDusk, type TextSize } from '../../theme/appearance';
import { useSkyline } from '../../theme/skylineHooks';
import { C, S } from '../../theme/tokens';
import { sizeFor } from '../lib/core';
import { useHandy, useHandyStore } from '../store';
import { Strip } from './Strip';

const K = 'app.handy.live.', SIDE = 'vl.handy.side', ASKED = 'vl.handy.bigger', WEEK = 7 * 86_400_000, BIGGER: Partial<Record<TextSize, TextSize>> = { s: 'm', m: 'l', l: 'xl' };
const box = { flex: 1 };

export function HandyRoot({ go, children }: { go: (page: string) => void; children: React.ReactNode }) {
  const { height } = useWindowDimensions(), reach = useHandy('set-within-thumb-reach') && Platform.OS !== 'web' && height >= 640, shaky = useHandy('family-shaky-finger-help'); useDusk();
  const y = useRef(new Animated.Value(0)).current, [down, setDown] = useState(false), still = useReduceMotion(), page = useRoute(s => s.name), free = Math.round(height * 0.38);
  const move = (on: boolean) => { setDown(on); if (still) { y.setValue(on ? free : 0); return; } Animated.spring(y, { toValue: on ? free : 0, speed: 18, bounciness: 2, useNativeDriver: true }).start(); };
  useEffect(() => { if (!down) return; const h = setTimeout(() => move(false), 8000); return () => clearTimeout(h); }, [down]);
  useEffect(() => { if (down) move(false); }, [page, reach]);      // the next page starts at its place
  const taps = useMisses(shaky);
  return <View style={{ flex: 1 }}>
    {down ? <Pressable onPress={() => move(false)} accessibilityRole="button" accessibilityLabel={$t(K + 'reach_back', 'Put the page back')} style={{ position: 'absolute', left: 0, right: 0, top: 0, height: free }} /> : null}
    <Animated.View {...taps.hear} style={reach ? [box, { transform: [{ translateY: y }] }] : box}>{children}</Animated.View>
    {reach && !down && page && !quiet() ? <Pull height={height} onPull={() => move(true)} /> : null}
    {taps.ask && !quiet() ? <Bigger go={go} onDone={taps.done} /> : null}
  </View>;
}

/** A thin line at the side. A tap brings the top of the page down; a long press puts the line on the other side. */
function Pull({ height, onPull }: { height: number; onPull: () => void }) {
  const [left, setLeft] = useState(false), sky = useSkyline('glow'); useEffect(() => { AsyncStorage.getItem(SIDE).then(v => setLeft(v === 'l')).catch(() => {}); }, []);
  const other = () => { setLeft(v => { AsyncStorage.setItem(SIDE, v ? 'r' : 'l').catch(() => {}); return !v; }); };
  return <Pressable onPress={onPull} onLongPress={other} accessibilityRole="button" accessibilityLabel={$t(K + 'reach', 'Bring the top of the page down')} accessibilityHint={$t(K + 'reach_side', 'Hold it to put it on the other side')}
    style={{ position: 'absolute', top: Math.round(height * 0.54), [left ? 'left' : 'right']: 0, width: 24, height: 88, justifyContent: 'center', alignItems: left ? 'flex-start' : 'flex-end' }}>
    <View style={{ width: 5, height: 56, borderRadius: 3, marginHorizontal: 2, opacity: 0.6, backgroundColor: sky?.c.accent ?? C.violet }} /></Pressable>;
}

/** A tap on nothing and, within two seconds, a tap on something close by: that finger missed. */
function useMisses(on: boolean) {
  const nothing = useRef(false), start = useRef({ x: 0, y: 0, t: 0, many: false }), last = useRef<{ x: number; y: number; t: number } | null>(null), far = useRef<{ d: number; t: number }[]>([]); const [ask, setAsk] = useState(false);
  const up = (e: GestureResponderEvent) => {
    const n = e.nativeEvent, s = start.current, empty = nothing.current, now = Date.now(); nothing.current = false; if (s.many || now - s.t > 500 || Math.hypot(n.pageX - s.x, n.pageY - s.y) > 10) return;
    if (empty) { last.current = { x: s.x, y: s.y, t: now }; return; } const l = last.current; last.current = null; if (!l || now - l.t > 2000) return;
    const d = Math.hypot(s.x - l.x, s.y - l.y); if (d < 4 || d > 60) return; far.current = [...far.current.filter(m => now - m.t < 600_000), { d, t: now }]; if (far.current.length < 4 || sizeFor(far.current.map(m => m.d), 44) <= 44) return;
    far.current = []; AsyncStorage.getItem(ASKED).then(v => { if (now - Number(v ?? 0) < WEEK) return; AsyncStorage.setItem(ASKED, String(now)).catch(() => {}); setAsk(true); }).catch(() => {});
  };
  const hear = on ? { onStartShouldSetResponder: () => { nothing.current = true; return false; }, onTouchStart: (e: GestureResponderEvent) => { const n = e.nativeEvent; start.current = { x: n.pageX, y: n.pageY, t: Date.now(), many: (n.touches?.length ?? 1) > 1 }; }, onTouchEnd: up } : {};
  return { hear, ask: on && ask, done: () => setAsk(false) };
}
function Bigger({ go, onDone }: { go: (page: string) => void; onDone: () => void }) {
  const next = BIGGER[a11yPrefs().text], elder = useSwitch('elderMode'), has = useElder(s => s.d?.on === true), top = useSafeAreaInsets().top; if (!next && (!elder || has)) return null;
  return <View pointerEvents="box-none" style={{ position: 'absolute', left: S.md, right: S.md, top: top + S.sm }}><Strip id="family-shaky-finger-help" icon="users" onClose={onDone} style={{ elevation: 6, shadowColor: '#000', shadowOpacity: 0.15, shadowRadius: 8, shadowOffset: { width: 0, height: 2 } }}
    big={$t(K + 'missed', 'Are the buttons too small?')} sub={$t(K + 'missed_words', 'A few taps went beside a button. Letters and buttons can be bigger.')}
    acts={[...(next ? [{ label: $t(K + 'bigger', 'Make them bigger'), main: true, on: () => { onDone(); return setA11y({ ...a11yPrefs(), text: next }); } }] : []), ...(elder && !has ? [{ label: $t(K + 'four_big', 'Show four big buttons'), main: !next, on: () => { onDone(); go('ElderMode'); } }] : [])]} /></View>;
}

/** Away for a minute and the sun went down meanwhile: the other look, the open page stays. Switched off by the admin or hidden: the usual look again. */
function useDusk() {
  const on = useHandy('set-dark-at-dusk'), known = useHandyStore(s => !!s.got);
  useEffect(() => { if (known && !on && duskAt()) void setDusk(null); }, [known, on]);
  useEffect(() => { if (!on) return; let left = 0; const s = AppState.addEventListener('change', v => { if (v !== 'active') { left = left || Date.now(); return; } const away = left ? Date.now() - left : 0; left = 0; if (away > 60_000 && !quiet()) redressForDusk(); }); return () => s.remove(); }, [on]);
}
