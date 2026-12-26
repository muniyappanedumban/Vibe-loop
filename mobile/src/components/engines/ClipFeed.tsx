// Video feed extras (clipFeedPlus, OFF; owner 26 Dec 2026): two taps burst into hearts where the finger is, and the next video can come after the admin's seconds,
// with a thin line that shows how long is left. With reduced motion or a screen reader the feed never moves by itself.
import React, { forwardRef, useEffect, useImperativeHandle, useRef, useState } from 'react';
import { AccessibilityInfo, Animated, Easing, Platform, View } from 'react-native';
import Svg, { Path } from 'react-native-svg';
import { useEngineRun } from '../../lib/engineRun';
import { useEngineValues } from '../../lib/socialEngines';
import { Floaters, HEART, type FloatRef } from './Floaters';
import { DUR } from '../../theme/motionTokens';
const FULL = { position: 'absolute', left: 0, right: 0, top: 0, bottom: 0 } as const;
export type LoveRef = { /** where on the window */ love: (pageX: number, pageY: number) => void };
export const LoveBurst = forwardRef<LoveRef, object>(function LoveBurst(_p, ref) {
  const { clipLove } = useEngineValues('clipFeedPlus'); const { still } = useEngineRun('clipFeedPlus'); const box = useRef<React.ComponentRef<typeof View>>(null); const fly = useRef<FloatRef>(null); const v = useRef(new Animated.Value(0)).current; const [at, setAt] = useState<{ x: number; y: number; n: number } | null>(null); const size = clipLove * 0.9;
  useImperativeHandle(ref, () => ({ love: (px, py) => box.current?.measureInWindow((x0, y0, w, h) => { const x = px > 0 ? px - (x0 || 0) : (w || 360) / 2, y = py > 0 ? py - (y0 || 0) : (h || 640) * 0.42; setAt(o => ({ x, y, n: (o?.n ?? 0) + 1 })); fly.current?.add(x, y, { n: 9, size: 24, up: 170, side: 100 }); }) }), []);
  useEffect(() => { if (!at) return; v.setValue(0); const a = Animated.timing(v, { toValue: 1, duration: DUR.calm, easing: Easing.linear, useNativeDriver: true }); a.start(({ finished }) => { if (finished) setAt(null); }); return () => a.stop(); }, [at?.n, v]);   // eslint-disable-line react-hooks/exhaustive-deps
  return <View ref={box} collapsable={false} pointerEvents="none" accessibilityElementsHidden importantForAccessibility="no-hide-descendants" style={FULL}>
    {at ? <Animated.View style={{ position: 'absolute', left: at.x - size / 2, top: at.y - size / 2, opacity: v.interpolate({ inputRange: [0, 0.65, 1], outputRange: [1, 1, 0] }), transform: still ? [] : [{ translateY: v.interpolate({ inputRange: [0, 1], outputRange: [0, -30] }) }, { scale: v.interpolate({ inputRange: [0, 0.16, 0.28, 0.7, 1], outputRange: [0.2, 1.15, 1, 1, 1.3] }) }, { rotate: '-10deg' }] }}>
      <Svg width={size} height={size} viewBox="0 0 24 24"><Path d={HEART} fill="#ff3355" /><Path d="M6.200 6.600c.7-1 1.800-1.500 2.900-1.300" stroke="rgba(255,255,255,.75)" strokeWidth={1.300} strokeLinecap="round" fill="none" /></Svg></Animated.View> : null}
    <Floaters ref={fly} engine="clipFeedPlus" most={27} /></View>;
});
/** The line under a video: full, then the next one comes. `hold`: stopped, a list is open, the person is on another screen. */
export function NextLine({ id, hold, bottom, onNext }: { id: string; hold: boolean; bottom: number; onNext: (id: string) => void }) {
  const { clipNext } = useEngineValues('clipFeedPlus'); const { still } = useEngineRun('clipFeedPlus'); const [reader, setReader] = useState(false); const v = useRef(new Animated.Value(0)).current; const done = useRef(0); const go = useRef(onNext); go.current = onNext;
  useEffect(() => { if (Platform.OS === 'web') return; AccessibilityInfo.isScreenReaderEnabled().then(setReader).catch(() => {}); const s = AccessibilityInfo.addEventListener('screenReaderChanged', setReader); return () => s?.remove?.(); }, []);
  const on = clipNext > 0 && !still && !reader;
  useEffect(() => { done.current = 0; v.setValue(0); }, [id, v]);
  useEffect(() => { if (!on || hold) return; const from = done.current, t0 = Date.now(); const a = Animated.timing(v, { toValue: 1, duration: clipNext * 1000 * (1 - from), easing: Easing.linear, useNativeDriver: false }); a.start(({ finished }) => { if (finished) go.current(id); });
    return () => { a.stop(); done.current = Math.min(1, from + (Date.now() - t0) / (clipNext * 1000)); }; }, [on, hold, id, clipNext, v]);
  if (!on) return null;
  return <View pointerEvents="none" style={{ position: 'absolute', left: 0, right: 0, bottom, height: 3, backgroundColor: 'rgba(255,255,255,.3)' }}><Animated.View style={{ height: 3, backgroundColor: '#fff', width: v.interpolate({ inputRange: [0, 1], outputRange: ['0%', '100%'] }) }} /></View>;
}
/** How the swipe lands: 10 is the phone's own quick stop, lower is softer. */
export const snapRate = (snap: number) => { const k = (Math.max(2, Math.min(20, snap)) - 2) / 18; return Platform.OS === 'ios' ? 0.998 - 0.018 * k : 0.985 - 0.191 * k; };
