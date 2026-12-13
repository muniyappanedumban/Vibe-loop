// Renders canvas text/emoji stickers (backend layers.Sticker: kind, value, x, y 0..1, scale, rot, color, photo, and since filters part 2
// anim, align, outline, art, place) on a post's first photo or a Blink. Meme top/bottom text (Memeforge) uses this too.
import React, { useEffect, useRef, useState } from 'react';
import { liveSheet } from '../theme/liveSheet';
import { Animated, Easing, View, Text, StyleSheet } from 'react-native';
import { useLooksOn } from '../lib/config';
import { useStillFor } from '../lib/motion';
import { shownLayers, themeOf, typed, type Layer } from '../lib/layers';
import { CanvasArt } from './CanvasArt';
import { Icon } from './Icon';
import { Theme } from './Theme';
import Svg, { Path, G } from 'react-native-svg';
import { place } from '../lib/placement';
import { pathOf, type Stroke as LStroke } from '../lib/layerDoc';
import { svgD } from '../lib/drawPath';

export type CanvasSticker = Layer;

/** Plays once when it appears (wave: three times). Reduce Motion: drawn as it ends. */
function Anim({ l, children }: { l: Layer; children: React.ReactNode }) {
  const rm = useStillFor('both.canvas_text_anim'); const still = rm || !l.anim || l.anim === 'type'; const v = useRef(new Animated.Value(still ? 1 : 0)).current;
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
/** The words have a dark shadow; a drawing inside a Text gets none, so a darker pin stands behind it (a white pin on a bright sky). */
function Pin({ size, color }: { size: number; color: string }) {
  return <View style={{ width: size, height: size }}><View style={StyleSheet.absoluteFill}><Icon name="pin" size={size} color="#000000" stroke={5} duo={false} /></View><View style={StyleSheet.absoluteFill}><Icon name="pin" size={size} color={color} duo={false} /></View></View>;
}
function Typed({ l, style, lines }: { l: Layer; style: any; lines: number }) {
  const rm = useStillFor('both.canvas_text_anim'); const on = l.anim === 'type' && !rm; const [ms, setMs] = useState(0);
  useEffect(() => { if (!on) return; setMs(0); const t0 = Date.now(); const h = setInterval(() => { const d = Date.now() - t0; setMs(d); if (typed(l.value, d) === l.value) clearInterval(h); }, 60); return () => clearInterval(h); }, [on, l.value]);
  return <Text style={style} numberOfLines={lines} accessibilityLabel={l.tag === 'place' ? `Place: ${l.value}` : l.value}>{l.tag === 'place' ? <><Pin size={Math.round((StyleSheet.flatten(style).fontSize ?? 18) * 0.9)} color={l.color ?? '#FFFFFF'} />{' '}</> : null}{on ? typed(l.value, ms) : l.value}</Text>;
}

/** R187 draw layers (kind 'draw', per photo): drawn in the layer's own box with the same placement, turn, flip and opacity the export uses. */
function DrawLayers({ layers }: { layers: any[] }) {
  return <>{layers.map((d, i) => {
    const aspect = typeof d.aspect === 'number' && d.aspect > 0 ? d.aspect : 1;
    const p = place(d, 1, aspect, aspect);
    const pw = p.w, ph = p.h;
    return <Svg key={i} viewBox={`0 0 1 ${aspect}`} preserveAspectRatio="none" style={StyleSheet.absoluteFill} pointerEvents="none">
      {/* as the export: flip in the layer's own box (about its centre), then the turn; the layer's opacity on the whole drawing */}
      <G opacity={typeof d.opacity === 'number' ? Math.max(0.05, Math.min(1, d.opacity)) : 1}
        transform={`rotate(${p.rot} ${p.cx} ${p.cy}) translate(${p.cx} ${p.cy}) scale(${d.flipX ? -1 : 1} ${d.flipY ? -1 : 1}) translate(${-p.cx} ${-p.cy})`}>
        {(Array.isArray(d.strokes) ? d.strokes : []).map((st: LStroke, k: number) => {
          if (!st || !Array.isArray(st.points) || st.points.length < 2) return null;   // one bad stroke never breaks the card
          const t = st.tool === 'pen' || !st.tool ? null : st.tool;
          const pts = (t ? pathOf(st) : st.points) ?? [];
          const mapped = pts.map(([x, y]) => [p.cx - pw / 2 + x * pw, p.cy - ph / 2 + y * ph] as [number, number]);
          return <Path key={k} d={svgD([mapped], 1, 1)} stroke={st.color} strokeWidth={st.width * pw} strokeLinecap="round" strokeLinejoin="round" fill="none" opacity={st.opacity ?? 1} />;
        })}
      </G>
    </Svg>;
  })}</>;
}

export function CanvasText({ stickers, photo = 0, base = 26, play = true }: { stickers?: CanvasSticker[] | null; photo?: number; base?: number; play?: boolean }) {
  const all = shownLayers(stickers, photo, useLooksOn()); const theme = themeOf(all); const list = all.filter(l => l.kind !== 'theme');
  const draws = Array.isArray(stickers) ? (stickers as any[]).filter(d => d && d.kind === 'draw' && (d.photo ?? 0) === photo) : [];
  if (!all.length && !draws.length) return null;
  return (
    <View pointerEvents="none" style={StyleSheet.absoluteFill}>
      {theme ? <Theme theme={theme} play={play} /> : null}
      <DrawLayers layers={draws} />
      {list.map((s, i) => (
        // lines in the lower half grow upwards from their anchor, so a two-line bottom caption never runs off the photo
        <View key={i} style={[{ position: 'absolute', left: 0, right: 0, alignItems: 'center', transform: [{ rotate: `${s.rot ?? 0}deg` }], ...(s.opacity != null && s.opacity < 1 ? { opacity: Math.max(0.05, s.opacity) } : {}) },
          s.y > 0.5 ? { bottom: `${(1 - s.y) * 100}%` } : { top: `${s.y * 100}%` }]}>
          <Anim l={s}>{s.kind === 'art' ? <View style={{ marginLeft: `${(s.x - 0.5) * 200}%` as any }}><CanvasArt art={s.value} size={base * 2.4 * (s.scale ?? 1)} /></View>
            : <Typed l={s} lines={2} style={[st.t, { fontSize: base * (s.scale ?? 1), color: s.color ?? '#FFFFFF', marginLeft: `${(s.x - 0.5) * 200}%` as any }, s.align ? { textAlign: s.align } : null, s.outline ? st.o : null]} />}</Anim>
        </View>))}
    </View>
  );
}
const st = liveSheet(() => StyleSheet.create({ t: { fontWeight: '900', textAlign: 'center', paddingHorizontal: 12, textShadowColor: '#000', textShadowOffset: { width: 0, height: 0 }, textShadowRadius: 6, letterSpacing: 0.5 }, o: { textShadowRadius: 1, textShadowOffset: { width: 1.5, height: 1.5 }, letterSpacing: 1 } }));
