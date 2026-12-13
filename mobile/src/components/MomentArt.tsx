// R114 port: one small drawing that moves once for something that just happened (decoration; the words stay on the page).
// Behind features.momentArt (OFF = renders nothing). Reduce Motion, or the key's motion switch off: the final frame, still.
import React, { useEffect, useRef } from 'react';
import { Animated, View } from 'react-native';
import { DUR, EASE } from '../theme/motionTokens';
import { SvgXml } from 'react-native-svg';
import { useFeature } from '../lib/config';
import { useMotion, useReduceMotion } from '../lib/motion';
import { finalFrame, framesOf, layerXml, sceneOf } from '../lib/momentArt';

const NAME: Record<string, string> = { x: 'translateX', y: 'translateY', s: 'scale', sx: 'scaleX', sy: 'scaleY', r: 'rotate', rx: 'rotateX', ry: 'rotateY', kx: 'skewX' };
const DEG = new Set(['r', 'rx', 'ry', 'kx']);
let seq = 0;

function Layer({ xml, move, v, size, still }: { xml: string; move: string; v: Animated.Value; size: number; still: boolean }) {
  const f = framesOf(move);
  const end = finalFrame(f);
  const at = (k: string): any => (still ? (DEG.has(k) ? `${end[k]}deg` : end[k])
    : v.interpolate({ inputRange: f[k].map(p => p[0]), outputRange: DEG.has(k) ? f[k].map(p => `${p[1]}deg`) : f[k].map(p => p[1]) } as any));
  const t = Object.keys(f).filter(k => NAME[k]).map(k => ({ [NAME[k]]: at(k) }));
  // a line that draws itself: shown as a fade (stroke offsets can't use the native driver)
  const dash = f.dash ? (still ? (end.dash > 0 ? 0 : 1) : f.dash[0][1] > 0 ? v : v.interpolate({ inputRange: [0, 1], outputRange: [1, 0] })) : 1;
  return <Animated.View style={{ position: 'absolute', width: size, height: size, opacity: f.o ? at('o') : dash, transform: (t.length ? [{ perspective: 600 }, ...t] : []) as any }}><SvgXml xml={xml} width={size} height={size} /></Animated.View>;
}

export function MomentArt({ motionKey, trigger, size = 40 }: { motionKey: string; trigger?: unknown; size?: number }) {
  const on = useFeature('momentArt');
  const reduced = useReduceMotion();
  const moves = useMotion(motionKey);
  const still = reduced || !moves;
  const v = useRef(new Animated.Value(still ? 1 : 0)).current;
  const uid = useRef(`ma${++seq}_`).current;
  const x = sceneOf(motionKey);
  useEffect(() => {
    if (!on || !x || still) { v.setValue(1); return; }
    v.setValue(0);
    const a = Animated.timing(v, { toValue: 1, duration: DUR.long, easing: EASE.back, useNativeDriver: true });
    a.start(); return () => a.stop();
  }, [on, still, motionKey, trigger]);
  if (!on || !x) return null;
  return (
    <View pointerEvents="none" accessibilityElementsHidden importantForAccessibility="no-hide-descendants" aria-hidden style={{ width: size, height: size }}>
      {([0, 1, 2] as const).map(i => <Layer key={i} xml={layerXml(x, i, uid)} move={x.moves[i]} v={v} size={size} still={still} />)}
    </View>
  );
}
