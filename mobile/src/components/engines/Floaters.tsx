// Small marks that fly up and fade: hearts on a vote, on a double tap, in a live room. One list for all of them; with reduced motion nothing flies.
import React, { forwardRef, useImperativeHandle, useRef, useState } from 'react';
import { Animated, Easing, Text, View } from 'react-native';
import Svg, { Path } from 'react-native-svg';
import { useEngineRun } from '../../lib/engineRun';
import type { EngineName } from '../../lib/socialEngines.data';
import { DUR } from '../../theme/motionTokens';
export const HEART = 'M12 21C5 15.500 2 12 2 8a5 5 0 0 1 10-1.500A5 5 0 0 1 22 8c0 4-3 7.500-10 13Z';
export const COLOURS = ['#FF3D6E', '#FFD23F', '#7A5CFF', '#23C7A8', '#FF8A3D', '#4DA3FF'];
export type FloatRef = { add: (x: number, y: number, o?: { n?: number; mark?: string; size?: number; up?: number; side?: number }) => void };
type One = { id: number; x: number; y: number; dx: number; dy: number; size: number; mark?: string; c: string; r: number; v: Animated.Value };
/** A layer over its parent. `mark`: an emoji; without one a heart in one of the colours. `engine`: whose running mode counts; in power saver a third of them fly. */
export const Floaters = forwardRef<FloatRef, { engine: EngineName; most?: number }>(function Floaters({ engine, most = 40 }, ref) {
  const { still, save } = useEngineRun(engine); const [list, setList] = useState<One[]>([]); const n = useRef(0);
  useImperativeHandle(ref, () => ({ add: (x, y, o = {}) => { if (still) return; const side = o.side ?? 70, up = o.up ?? 130;
    const fresh = Array.from({ length: save ? Math.ceil((o.n ?? 1) / 3) : o.n ?? 1 }, (): One => { const v = new Animated.Value(0); const id = ++n.current; const one: One = { id, x, y, dx: (Math.random() * 2 - 1) * side, dy: -up * (0.6 + Math.random() * 0.7), size: (o.size ?? 22) * (0.7 + Math.random() * 0.6), mark: o.mark, c: COLOURS[id % COLOURS.length], r: Math.random() * 60 - 30, v };
      Animated.timing(v, { toValue: 1, duration: DUR.longer + Math.random() * 500, easing: Easing.out(Easing.quad), useNativeDriver: true }).start(() => setList(l => l.filter(q => q.id !== id))); return one; });
    setList(l => [...l, ...fresh].slice(-most)); } }), [still, save, most]);
  return <View pointerEvents="none" accessibilityElementsHidden importantForAccessibility="no-hide-descendants" style={{ position: 'absolute', left: 0, right: 0, top: 0, bottom: 0 }}>{list.map(o => <Animated.View key={o.id} style={{ position: 'absolute', left: o.x - o.size / 2, top: o.y - o.size / 2, opacity: o.v.interpolate({ inputRange: [0, 0.65, 1], outputRange: [1, 1, 0] }), transform: [{ translateX: o.v.interpolate({ inputRange: [0, 1], outputRange: [0, o.dx] }) }, { translateY: o.v.interpolate({ inputRange: [0, 1], outputRange: [0, o.dy] }) }, { rotate: `${o.r}deg` }, { scale: o.v.interpolate({ inputRange: [0, 0.15, 1], outputRange: [0.3, 1.1, 0.8] }) }] }}>
    {o.mark ? <Text style={{ fontSize: o.size, color: '#fff' }}>{o.mark}</Text> : <Svg width={o.size} height={o.size} viewBox="0 0 24 24"><Path d={HEART} fill={o.c} /></Svg>}</Animated.View>)}</View>;
});
