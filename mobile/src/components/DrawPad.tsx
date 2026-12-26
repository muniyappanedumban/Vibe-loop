// R90 drawing on posts (features.postDrawing, OFF): a box to draw on with a finger; the drawing lies over the whole picture.
// Each stroke keeps its own colour and pen; Undo and Clear. Saved as the post's canvas.drawing (lib/drawPath, server Darkroom).
import { colourName } from '../lib/colourName';
import React, { useMemo, useRef, useState } from 'react';
import { PanResponder, Pressable, Text, View } from 'react-native';
import Svg, { Path } from 'react-native-svg';
import { t as $t, useSwitch } from '../lib/config';
import { pathOf, SHAPE_TOOLS, TOOLS, type Stroke as LStroke, type Tool } from '../lib/layerDoc';
import { C, S, T } from '../theme/tokens';
import { Btn, Chip } from './UI';
import { useSkyline } from '../theme/skylineHooks';   // R190 Skyline tokens
import { SnapBar, useSnap } from '../engines/Snap';
import { COLORS, SIZES } from '../lib/layers';
import { MAX_STROKES, svgD, type Stroke } from '../lib/drawPath';

/** tool and opacity are set only by the R187 tools, which show only while drawLayers is ON; saving them is the draw-layer save (the next ref). */
export type DrawStroke = { pts: Stroke; color: string; width: number; tool?: Tool; opacity?: number };
const TOOL_NAME: Record<Tool, string> = { pen: 'Pen', marker: 'Marker', highlighter: 'Highlighter', line: 'Line', arrow: 'Arrow', circle: 'Circle', rect: 'Rectangle' };
const OPACITY: [string, number][] = [['100%', 1], ['60%', 0.6], ['30%', 0.3]];
export function DrawPad({ strokes, onChange }: { strokes: DrawStroke[]; onChange: (s: DrawStroke[]) => void }) {
  const sky = useSkyline('glow');   // R190 Skyline (OFF = today's look): the box's corner and frame; the drawing ground stays dark so every pen colour reads
  const [w, setW] = useState(0); const h = Math.round(w * 1.25); const cur = useRef<Stroke | null>(null); const [, tick] = useState(0);
  const [color, setColor] = useState<string>(COLORS[2]); const [size, setSize] = useState(1);
  // R187 tools: only while drawLayers is ON (default OFF: the pen as today)
  const drawOn = useSwitch('drawLayers'); const [tool, setTool] = useState<Tool>('pen'); const [opacity, setOpacity] = useState(1);
  const pt = (e: any): [number, number] => [Math.max(0, Math.min(1, e.nativeEvent.locationX / (w || 1))), Math.max(0, Math.min(1, e.nativeEvent.locationY / (h || 1)))];
  const snap = useSnap(), clean = snap.on && (!drawOn || tool === 'pen' || tool === 'marker' || tool === 'highlighter'); const now = useRef(strokes); now.current = strokes;      // rough shapes become clean ones (doodleSnap, OFF)
  const pan = useMemo(() => PanResponder.create({
    onStartShouldSetPanResponder: () => true, onMoveShouldSetPanResponder: () => true,
    onPanResponderGrant: e => { snap.now(); if (now.current.length >= MAX_STROKES) return; cur.current = [pt(e)]; tick(x => x + 1); },
    onPanResponderMove: e => { if (!cur.current) return; cur.current.push(pt(e)); tick(x => x + 1); },
    onPanResponderRelease: () => { const s = cur.current; cur.current = null; if (!s || s.length < 2) return; const shape = drawOn && (SHAPE_TOOLS as string[]).includes(tool); const give = (pts: Stroke) => { cur.current = null; now.current = [...now.current, { pts, color, width: 4 * size, ...(drawOn ? { tool, opacity } : {}) }]; onChange(now.current); }; if (shape) return give([s[0], s[s.length - 1]]); if (!clean) return give(s); snap.go(s, 1.25, p => { cur.current = p; tick(x => x + 1); }, give); },
    onPanResponderTerminate: () => { cur.current = null; },
  }), [w, h, strokes, color, size, drawOn, tool, opacity, clean, snap.go, snap.now]);
  return <View style={{ marginTop: S.sm }}>
    <Text style={T.small}>{$t("app.components.DrawPad.hint", "Draw in the box. It lies over your whole picture.")} {strokes.length}/{MAX_STROKES}</Text>
    <View onLayout={e => setW(Math.min(e.nativeEvent.layout.width, 320))} style={{ width: '100%', alignItems: 'flex-start', marginTop: S.xs }}>
      <View {...pan.panHandlers} accessibilityLabel={$t("app.components.DrawPad.box", "Drawing box")} style={{ width: w || 1, height: h || 1, borderRadius: sky ? sky.radius.card : 14, ...(sky ? { borderWidth: 1, borderColor: sky.c.line } : {}), backgroundColor: C.night, overflow: 'hidden' }}>
        {w ? <Svg width={w} height={h}>{strokes.map((s, i) => s.tool && s.tool !== 'pen' ? <Path key={i} d={svgD([pathOf({ tool: s.tool, color: s.color, width: s.width / 360, opacity: s.opacity ?? 1, points: s.pts } as LStroke).map(([x, y]) => [x, y] as [number, number])], w, h)} stroke={s.color} strokeWidth={s.width * (w / 360)} strokeLinecap="round" strokeLinejoin="round" fill="none" opacity={s.opacity ?? 1} /> : <Path key={i} d={svgD([s.pts], w, h)} stroke={s.color} strokeWidth={s.width * (w / 360)} strokeLinecap="round" strokeLinejoin="round" fill="none" />)}{cur.current ? <Path d={svgD([cur.current], w, h)} stroke={color} strokeWidth={4 * size * (w / 360)} strokeLinecap="round" strokeLinejoin="round" fill="none" /> : null}</Svg> : null}
      </View>
    </View>
    <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: S.sm, marginTop: S.sm }}>{COLORS.map((c, i) => <Pressable key={c} onPress={() => setColor(c)} accessibilityRole="button" accessibilityLabel={`${$t("app.lib.colourName.pen", "Pen colour")} ${i + 1}: ${colourName(c)}`} hitSlop={4} accessibilityState={{ selected: color === c }} style={{ width: 32, height: 32, borderRadius: 16, backgroundColor: c, borderWidth: color === c ? 3 : 1, borderColor: color === c ? C.violet : C.line }} />)}</View>
    <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: S.sm, marginTop: S.sm }}>{SIZES.map(([n, s]) => <Chip key={n} label={n} active={size === s} onPress={() => setSize(s)} />)}</View>
    {drawOn ? <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: S.sm, marginTop: S.sm }}>{TOOLS.map(k => <Chip key={k} label={TOOL_NAME[k]} active={tool === k} onPress={() => setTool(k)} />)}{OPACITY.map(([n, o]) => <Chip key={n} label={n} active={opacity === o} onPress={() => setOpacity(o)} />)}</View> : null}
    <SnapBar snap={snap} onKeep={raw => { const l = now.current; if (l.length) onChange([...l.slice(0, -1), { ...l[l.length - 1], pts: raw }]); }} />
    <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: S.sm, marginTop: S.sm }}>
      <Btn small kind="ghost" title={$t("app.components.DrawPad.undo", "Undo")} disabled={!strokes.length} onPress={() => onChange(strokes.slice(0, -1))} />
      <Btn small kind="ghost" title={$t("app.components.DrawPad.clear", "Clear")} disabled={!strokes.length} onPress={() => onChange([])} />
    </View>
  </View>;
}
