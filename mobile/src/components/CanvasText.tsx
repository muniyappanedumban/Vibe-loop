// Renders canvas text/emoji stickers (backend layers.Sticker: kind, value, x, y 0..1, scale, rot, color, photo, and since filters part 2
// anim, align, outline, art, place) on a post's first photo or a Blink. Meme top/bottom text (Memeforge) uses this too.
import React, { useEffect, useRef, useState } from 'react';
import { Animated, Easing, View, Text, StyleSheet } from 'react-native';
import { useLooksOn, useConfig } from '../lib/config';
import Svg, { Path } from 'react-native-svg';
import { decode, svgD, drawingOn } from '../lib/drawPath';
import { useReduceMotion } from '../lib/motion';
import { shownLayers, shownDraws, themeOf, typed, type Layer } from '../lib/layers';
import { CanvasArt } from './CanvasArt';
import { Theme } from './Theme';

export type CanvasSticker = Layer;

/** Plays once when it appears (wave: three times). Reduce Motion: drawn as it ends. */
function Anim({ l, children }: { l: Layer; children: React.ReactNode }) {
  const rm = useReduceMotion(); const still = rm || !l.anim || l.anim === 'type'; const v = useRef(new Animated.Value(still ? 1 : 0)).current;
  useEffect(() => {
    if (still) { v.setValue(1); return; } v.setValue(0);
    const one = Animated.timing(v, { toValue: 1, duration: l.anim === 'wave' ? 900 : 600, easing: l.anim === 'pop' ? Easing.out(Easing.back(2)) : Easing.inOut(Easing.quad), useNativeDriver: true });
    const a = l.anim === 'wave' ? Animated.loop(one, { iterations: 3 }) : one; a.start(); return () => a.stop();
  }, [still, l.anim]);
  if (still) return <>{children}</>;
  const s = l.anim === 'fade' ? { opacity: v } : l.anim === 'rise' ? { opacity: v, transform: [{ translateY: v.interpolate({ inputRange: [0, 1], outputRange: [24, 0] }) }] }
    : l.anim === 'pop' ? { transform: [{ scale: v.interpolate({ inputRange: [0, 1], outputRange: [0.3, 1] }) }] } : { transform: [{ translateY: v.interpolate({ inputRange: [0, 0.25, 0.75, 1], outputRange: [0, -8, 8, 0] }) }] };
  return <Animated.View style={s}>{children}</Animated.View>;
}
function Typed({ l, style, lines }: { l: Layer; style: any; lines: number }) {
  const rm = useReduceMotion(); const on = l.anim === 'type' && !rm; const [ms, setMs] = useState(0);
  useEffect(() => { if (!on) return; setMs(0); const t0 = Date.now(); const h = setInterval(() => { const d = Date.now() - t0; setMs(d); if (typed(l.value, d) === l.value) clearInterval(h); }, 60); return () => clearInterval(h); }, [on, l.value]);
  return <Text style={style} numberOfLines={lines} accessibilityLabel={l.tag === 'place' ? `Place: ${l.value}` : l.value}>{l.tag === 'place' ? '📍 ' : ''}{on ? typed(l.value, ms) : l.value}</Text>;
}

export function CanvasText({ stickers, photo = 0, base = 26, play = true }: { stickers?: CanvasSticker[] | null; photo?: number; base?: number; play?: boolean }) {
  const drawOn = useConfig(c => drawingOn(c.cfg.features as any)); const [box, setBox] = useState({ w: 0, h: 0 });   // R90 drawing (OFF)
  const looksOn = useLooksOn(); const all = shownLayers(stickers, photo, useLooksOn()); const theme = themeOf(all); const list = all.filter(l => l.kind !== 'theme'); const draws = shownDraws(stickers, photo, looksOn && drawOn);
  if (!all.length && !draws.length) return null;
  return (
    <View pointerEvents="none" style={StyleSheet.absoluteFill} onLayout={e => setBox({ w: e.nativeEvent.layout.width, h: e.nativeEvent.layout.height })}>
      {theme ? <Theme theme={theme} play={play} /> : null}
      {draws.length && box.w ? <Svg width={box.w} height={box.h} style={StyleSheet.absoluteFill} accessibilityLabel="Drawing">{draws.map((d, i) => <Path key={`d${i}`} d={svgD(decode(d.value), box.w, box.h)} stroke={d.color ?? '#FFFFFF'} strokeWidth={4 * (d.scale ?? 1)} strokeLinecap="round" strokeLinejoin="round" fill="none" />)}</Svg> : null}
      {list.map((s, i) => (
        // lines in the lower half grow upwards from their anchor, so a two-line bottom caption never runs off the photo
        <View key={i} style={[{ position: 'absolute', left: 0, right: 0, alignItems: 'center', transform: [{ rotate: `${s.rot ?? 0}deg` }] },
          s.y > 0.5 ? { bottom: `${(1 - s.y) * 100}%` } : { top: `${s.y * 100}%` }]}>
          <Anim l={s}>{s.kind === 'art' ? <View style={{ marginLeft: `${(s.x - 0.5) * 200}%` as any }}><CanvasArt art={s.value} size={base * 2.4 * (s.scale ?? 1)} /></View>
            : <Typed l={s} lines={2} style={[st.t, { fontSize: base * (s.scale ?? 1), color: s.color ?? '#FFFFFF', marginLeft: `${(s.x - 0.5) * 200}%` as any }, s.align ? { textAlign: s.align } : null, s.outline ? st.o : null]} />}</Anim>
        </View>))}
    </View>
  );
}
const st = StyleSheet.create({ t: { fontWeight: '900', textAlign: 'center', paddingHorizontal: 12, textShadowColor: '#000', textShadowOffset: { width: 0, height: 0 }, textShadowRadius: 6, letterSpacing: 0.5 }, o: { textShadowRadius: 1, textShadowOffset: { width: 1.5, height: 1.5 }, letterSpacing: 1 } });
