// R90: a post's drawing (server Darkroom canvas.drawing) laid over its photo. Only while features.darkroom is on. Widths are
// in points on a 360-wide picture, scaled to the box, so a drawing looks the same on every screen.
import { t as $t } from '../lib/config';
import React, { useState } from 'react';
import { StyleSheet, View } from 'react-native';
import Svg, { Path } from 'react-native-svg';
import { useConfig } from '../lib/config';
import { drawingOn, fromServer, svgD } from '../lib/drawPath';
export function CanvasDrawing({ drawing, photo = 0 }: { drawing?: unknown; photo?: number }) {
  const on = useConfig(c => drawingOn(c.cfg.features as any)); const [box, setBox] = useState({ w: 0, h: 0 }); const xs = on ? fromServer(drawing, photo) : [];
  if (!xs.length) return null;
  return <View pointerEvents="none" style={StyleSheet.absoluteFill} onLayout={e => setBox({ w: e.nativeEvent.layout.width, h: e.nativeEvent.layout.height })} accessibilityLabel={$t("app.components.CanvasDrawing.drawing", "Drawing")}>
    {box.w ? <Svg width={box.w} height={box.h}>{xs.map((s, i) => <Path key={i} d={svgD([s.pts], box.w, box.h)} stroke={s.color} strokeWidth={s.width * (box.w / 360)} strokeLinecap="round" strokeLinejoin="round" fill="none" />)}</Svg> : null}
  </View>;
}
