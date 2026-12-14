// One design drawn from its draw steps (lib/designKinds). What the person sees is what is saved: the same drawing gives the PNG.
import React, { forwardRef, useImperativeHandle, useRef } from 'react';
import { Platform } from 'react-native';
import Svg, { Circle, G, Image as SvgImage, Path, Rect, Text as SvgText } from 'react-native-svg';
import type { Op } from '../lib/designKinds';

export type SheetRef = { png: (width: number, height: number) => Promise<string> };
export const DesignSheet = forwardRef<SheetRef, { ops: Op[]; w: number; h: number; shown: number; photoUri?: string | null }>(({ ops, w, h, shown, photoUri }, ref) => {
  const svg = useRef<any>(null);
  useImperativeHandle(ref, () => ({ png: (width, height) => new Promise<string>((ok, no) => {
    const t = setTimeout(() => no(new Error('The picture could not be made. Please try again.')), 10_000);      // no answer: say so instead of waiting for ever
    try { svg.current?.toDataURL((x: string) => { clearTimeout(t); x ? ok(x) : no(new Error('The picture could not be made. Please try again.')); }, { width, height }); } catch (e) { clearTimeout(t); no(e as Error); } }) }), []);
  return <Svg ref={svg} width={shown} height={shown * h / w} viewBox={`0 0 ${w} ${h}`}><G fontFamily={Platform.OS === 'web' ? 'system-ui, sans-serif' : undefined}>
    {ops.map((o, i) => o.t === 'rect' ? <Rect key={i} x={o.x} y={o.y} width={o.w} height={o.h} rx={o.r} fill={o.fill} opacity={o.opacity} />
      : o.t === 'text' ? <SvgText key={i} x={o.x} y={o.y} fontSize={o.size} fontWeight={o.weight ?? '400'} fill={o.fill} textAnchor={o.anchor ?? 'start'}>{o.text}</SvgText>
      : o.t === 'circle' ? <Circle key={i} cx={o.x} cy={o.y} r={o.r} fill={o.fill} />
      : o.t === 'path' ? <Path key={i} d={o.d} fill={o.fill ?? 'none'} stroke={o.stroke} strokeWidth={o.sw} strokeLinejoin="round" strokeLinecap="round" opacity={o.opacity} />
      : photoUri ? <SvgImage key={i} x={o.x} y={o.y} width={o.w} height={o.h} href={{ uri: photoUri }} preserveAspectRatio="xMidYMid slice" /> : null)}
  </G></Svg>;
});
