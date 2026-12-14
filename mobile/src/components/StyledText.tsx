// Text with a font, a style or a two-colour blend (features.magicFonts, OFF). Drawn the same way in backend/app/layer_export._styled_tile, which puts it
// into saved pictures. While a font is still on its way the usual one is shown.
import React, { useId, useState } from 'react';
import { StyleSheet, Text, View } from 'react-native';
import Svg, { Defs, LinearGradient, Path, Stop, Text as SText, TextPath } from 'react-native-svg';
import { useTextFont } from '../lib/textFonts';
import { underOf } from '../lib/shades';
import type { Layer } from '../lib/layers';

export const isStyled = (l: Layer) => !!(l.font || l.style || l.color2);

export function StyledText({ l, text, size, style, label }: { l: Layer; text: string; size: number; style?: any; label?: string }) {
  const family = useTextFont(l.font); const id = 'bl' + useId().replace(/[^a-zA-Z0-9]/g, ''); const [box, setBox] = useState({ w: 0, h: 0 });
  const ink = l.color ?? '#FFFFFF'; const blend = !!l.color2 && l.style !== 'stacked' && l.style !== 'glow'; const curve = l.style === 'curve'; const svg = blend || curve;
  const base = { fontSize: size, color: ink, textAlign: l.align ?? 'center', paddingHorizontal: size * 0.2, paddingVertical: size * 0.1, ...(family ? { fontFamily: family, fontWeight: 'normal' } : { fontWeight: '900' }) } as any;
  const shade = l.style === 'shadow' ? { textShadowColor: '#000', textShadowOffset: { width: size / 14, height: size / 14 }, textShadowRadius: 0.1 }
    : l.style === 'glow' ? { textShadowColor: l.color2 ?? '#7C5CFF', textShadowOffset: { width: 0, height: 0 }, textShadowRadius: size / 2.5 }
    : l.outline ? { textShadowColor: '#000', textShadowOffset: { width: 1.5, height: 1.5 }, textShadowRadius: 1 } : null;
  const deep = curve ? box.w * 0.12 : 0; const y = box.h * 0.72;
  const fill = blend ? `url(#${id})` : ink;
  const face = { fontFamily: family, fontWeight: family ? 'normal' : '900', fontSize: size, fill, textAnchor: 'middle', ...(l.outline ? { stroke: '#000', strokeWidth: size / 24 } : {}) } as any;
  return <View style={[style, curve ? { paddingBottom: deep } : null, l.style === 'label' ? { backgroundColor: underOf(ink), borderRadius: size / 4 } : null]}>
    {l.style === 'stacked' ? [2, 1].map(n => <Text key={n} accessible={false} importantForAccessibility="no" numberOfLines={1} style={[base, StyleSheet.absoluteFill, { color: n === 2 ? l.color2 ?? '#FFD24A' : '#E4572E', transform: [{ translateY: (size / 14) * n }] }]}>{text}</Text>) : null}
    <Text accessibilityLabel={label ?? text} numberOfLines={svg || l.style === 'stacked' ? 1 : 2} onLayout={svg ? e => { const { width: w, height: h } = e.nativeEvent.layout; if (w !== box.w || h !== box.h) setBox({ w, h }); } : undefined}
      style={[base, shade, svg && box.w ? { opacity: 0 } : null]}>{text}</Text>
    {svg && box.w ? <Svg width={box.w} height={box.h + deep} style={{ position: 'absolute', left: 0, top: 0 }} pointerEvents="none" accessible={false}>
      <Defs>{blend ? <LinearGradient id={id} x1="0" y1="0" x2="1" y2="0"><Stop offset="0" stopColor={ink} /><Stop offset="1" stopColor={l.color2!} /></LinearGradient> : null}
        {curve ? <Path id={id + 'p'} d={`M0 ${y + deep} Q${box.w / 2} ${y - deep} ${box.w} ${y + deep}`} /> : null}</Defs>
      {curve ? <SText {...face}><TextPath href={`#${id}p`} startOffset="50%">{text}</TextPath></SText> : <SText {...face} x={box.w / 2} y={y}>{text}</SText>}
    </Svg> : null}
  </View>;
}
