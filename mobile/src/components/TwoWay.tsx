// Two-way photo (features.twoWayPhoto, OFF): the front and back photo as one picture. Drag the small one anywhere, tap it to swap; it swaps by itself while nobody
// touches it. The author chose its shape. Without the switch the pair is shown the way it was (DualPhoto in PostMedia).
import React, { useEffect, useRef, useState } from 'react';
import { useArtId } from '../lib/artId';
import { Animated, PanResponder, View } from 'react-native';
import Svg, { ClipPath, Defs, Image as Photo, Path } from 'react-native-svg';
import { t as $t } from '../lib/config';
import { type DualLook, dualLook } from '../lib/dual';
import { useEngineRun } from '../lib/engineRun';
import { useEngineValues } from '../lib/socialEngines';
import { DUR } from '../theme/motionTokens';
const HEART = 'M50 96C20 74 0 58 0 32 0 13 13 2 27 2 38 2 46 9 50 18 54 9 62 2 73 2 87 2 100 13 100 32 100 58 80 74 50 96Z';
export function TwoWay({ look, w, h, pic, uris, plain, alts, onSwap }: { look?: Partial<DualLook> | null; w: number; h: number; pic: (i: number, w: number, h: number) => React.ReactNode; /** for the heart, which is cut from the photo itself */ uris: (string | null)[]; /** no edits on them */ plain: boolean; alts: (string | null | undefined)[]; onSwap?: (i: number) => void }) {
  const cut = useArtId('heart');
  const own = useEngineValues('twoWayPhoto'); const { still, save } = useEngineRun('twoWayPhoto'); const L = dualLook(look, own); const [big, setBig] = useState(0); const [from, setFrom] = useState<number | null>(null); const small = 1 - big; const shape = L.shape === 'heart' && !(plain && uris[0] && uris[1]) ? 'circle' : L.shape;
  const sw = Math.round((w * L.size) / 100), sh = Math.round(shape === 'rounded' ? sw * 1.35 : sw); const at = useRef(new Animated.ValueXY({ x: 14, y: 14 })).current; const pos = useRef({ x: 14, y: 14, touch: 0 }).current; const pop = useRef(new Animated.Value(1)).current; const grow = useRef(new Animated.Value(1)).current;
  const swap = () => { onSwap?.(small); setBig(small); if (still) return; setFrom(big); grow.setValue(0); Animated.timing(grow, { toValue: 1, duration: DUR.settle, useNativeDriver: false }).start(() => setFrom(null)); pop.setValue(0.4); Animated.spring(pop, { toValue: 1, speed: 14, bounciness: 10, useNativeDriver: false }).start(); };
  const now = useRef({ swap, w, h, sw, sh, still }); now.current = { swap, w, h, sw, sh, still };
  const pan = useRef(PanResponder.create({ onStartShouldSetPanResponder: () => true, onMoveShouldSetPanResponder: () => true, onPanResponderTerminationRequest: () => false, onPanResponderGrant: () => { pos.touch = Date.now(); }, onPanResponderMove: (_e, g) => at.setValue({ x: pos.x + g.dx, y: pos.y + g.dy }),
    onPanResponderRelease: (_e, g) => { const o = now.current; pos.touch = Date.now(); if (Math.hypot(g.dx, g.dy) < 6) { at.setValue(pos); o.swap(); return; } pos.x = pos.x + g.dx + o.sw / 2 < o.w / 2 ? 14 : o.w - 14 - o.sw; pos.y = Math.min(o.h - o.sh - 14, Math.max(14, pos.y + g.dy)); if (o.still) at.setValue(pos); else Animated.spring(at, { toValue: { x: pos.x, y: pos.y }, speed: 16, bounciness: 8, useNativeDriver: false }).start(); }, onPanResponderTerminate: () => at.setValue(pos) })).current;
  useEffect(() => { if (still || save || !L.every) return; const t = setInterval(() => { if (Date.now() - pos.touch > 3000) now.current.swap(); }, L.every * 1000); return () => clearInterval(t); }, [still, save, L.every, pos]);
  const R = Math.hypot(w, h); const cx = pos.x + sw / 2, cy = pos.y + sh / 2; const d = grow.interpolate({ inputRange: [0, 1], outputRange: [sw, R * 2] }); const left = Animated.subtract(cx, Animated.divide(d, 2)), top = Animated.subtract(cy, Animated.divide(d, 2));
  return <View style={{ width: w, height: h, overflow: 'hidden' }}>
    {pic(from ?? big, w, h)}
    {from !== null ? <Animated.View pointerEvents="none" style={{ position: 'absolute', left, top, width: d, height: d, borderRadius: Animated.divide(d, 2), overflow: 'hidden' }}><Animated.View style={{ position: 'absolute', width: w, height: h, left: Animated.multiply(left, -1), top: Animated.multiply(top, -1) }}>{pic(big, w, h)}</Animated.View></Animated.View> : null}
    <Animated.View {...pan.panHandlers} accessible accessibilityRole="button" accessibilityLabel={alts[small] ? `${$t('app.screens.PostMedia.swap_photos', 'Swap the two photos')}. ${alts[small]}` : $t('app.screens.PostMedia.swap_photos', 'Swap the two photos')} accessibilityActions={[{ name: 'activate' }]} onAccessibilityAction={swap} style={{ position: 'absolute', width: sw, height: sh, transform: [{ translateX: at.x }, { translateY: at.y }, { scale: pop }] }}>
      {shape === 'heart' ? <Svg width={sw} height={sh} viewBox="0 0 100 100"><Defs><ClipPath id={cut}><Path d={HEART} /></ClipPath></Defs><Photo href={{ uri: uris[small]! }} width="100" height="100" preserveAspectRatio="xMidYMid slice" clipPath={`url(#${cut})`} /><Path d={HEART} fill="none" stroke="#fff" strokeWidth={4} /></Svg>
        : <View pointerEvents="none" style={{ width: sw, height: sh, borderRadius: shape === 'circle' ? sw / 2 : 16, borderWidth: 3, borderColor: '#fff', overflow: 'hidden' }}>{pic(small, sw, sh)}</View>}
    </Animated.View></View>;
}
