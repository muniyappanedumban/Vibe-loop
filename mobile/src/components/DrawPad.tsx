// R90 drawing on posts (features.postDrawing, OFF): a box to draw on with a finger; the drawing lies over the whole picture.
// Each stroke keeps its own colour and pen; Undo and Clear. Saved as the post's canvas.drawing (lib/drawPath, server Darkroom).
import { colourName } from '../lib/colourName';
import React, { useMemo, useRef, useState } from 'react';
import { PanResponder, Pressable, Text, View } from 'react-native';
import Svg, { Path } from 'react-native-svg';
import { t as $t } from '../lib/config';
import { C, S, T } from '../theme/tokens';
import { Btn, Chip } from './UI';
import { COLORS, SIZES } from '../lib/layers';
import { MAX_STROKES, svgD, type Stroke } from '../lib/drawPath';

export type DrawStroke = { pts: Stroke; color: string; width: number };
export function DrawPad({ strokes, onChange }: { strokes: DrawStroke[]; onChange: (s: DrawStroke[]) => void }) {
  const [w, setW] = useState(0); const h = Math.round(w * 1.25); const cur = useRef<Stroke | null>(null); const [, tick] = useState(0);
  const [color, setColor] = useState<string>(COLORS[2]); const [size, setSize] = useState(1);
  const pt = (e: any): [number, number] => [Math.max(0, Math.min(1, e.nativeEvent.locationX / (w || 1))), Math.max(0, Math.min(1, e.nativeEvent.locationY / (h || 1)))];
  const pan = useMemo(() => PanResponder.create({
    onStartShouldSetPanResponder: () => true, onMoveShouldSetPanResponder: () => true,
    onPanResponderGrant: e => { if (strokes.length >= MAX_STROKES) return; cur.current = [pt(e)]; tick(x => x + 1); },
    onPanResponderMove: e => { if (!cur.current) return; cur.current.push(pt(e)); tick(x => x + 1); },
    onPanResponderRelease: () => { const s = cur.current; cur.current = null; if (s && s.length > 1) onChange([...strokes, { pts: s, color, width: 4 * size }]); },
    onPanResponderTerminate: () => { cur.current = null; },
  }), [w, h, strokes, color, size]);
  return <View style={{ marginTop: S.sm }}>
    <Text style={T.small}>{$t("app.components.DrawPad.hint", "Draw in the box. It lies over your whole picture.")} {strokes.length}/{MAX_STROKES}</Text>
    <View onLayout={e => setW(Math.min(e.nativeEvent.layout.width, 320))} style={{ width: '100%', alignItems: 'flex-start', marginTop: 6 }}>
      <View {...pan.panHandlers} accessibilityLabel={$t("app.components.DrawPad.box", "Drawing box")} style={{ width: w || 1, height: h || 1, borderRadius: 14, backgroundColor: C.night, overflow: 'hidden' }}>
        {w ? <Svg width={w} height={h}>{strokes.map((s, i) => <Path key={i} d={svgD([s.pts], w, h)} stroke={s.color} strokeWidth={s.width * (w / 360)} strokeLinecap="round" strokeLinejoin="round" fill="none" />)}{cur.current ? <Path d={svgD([cur.current], w, h)} stroke={color} strokeWidth={4 * size * (w / 360)} strokeLinecap="round" strokeLinejoin="round" fill="none" /> : null}</Svg> : null}
      </View>
    </View>
    <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 8, marginTop: 8 }}>{COLORS.map((c, i) => <Pressable key={c} onPress={() => setColor(c)} accessibilityRole="button" accessibilityLabel={`${$t("app.lib.colourName.pen", "Pen colour")} ${i + 1}: ${colourName(c)}`} hitSlop={4} accessibilityState={{ selected: color === c }} style={{ width: 32, height: 32, borderRadius: 16, backgroundColor: c, borderWidth: color === c ? 3 : 1, borderColor: color === c ? C.violet : C.line }} />)}</View>
    <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 8, marginTop: 8 }}>{SIZES.map(([n, s]) => <Chip key={n} label={n} active={size === s} onPress={() => setSize(s)} />)}</View>
    <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 8, marginTop: 8 }}>
      <Btn small kind="ghost" title={$t("app.components.DrawPad.undo", "Undo")} disabled={!strokes.length} onPress={() => onChange(strokes.slice(0, -1))} />
      <Btn small kind="ghost" title={$t("app.components.DrawPad.clear", "Clear")} disabled={!strokes.length} onPress={() => onChange([])} />
    </View>
  </View>;
}
