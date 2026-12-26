// Draws one icon of the LoopVib look inside an Svg of 24 by 24 (loopIconPaths.ts).
import React from 'react';
import { Circle, Path, Rect } from 'react-native-svg';
import { loopParts } from './loopIconPaths';
export const LoopIconParts = ({ text, color }: { text: string; color: string }) => <>{loopParts(text).map((p, i) => {
  const ink = p.full ? { fill: color, stroke: 'none' } : { fill: 'none', stroke: color };
  return p.at === 'circle' ? <Circle key={i} cx={p.n[0]} cy={p.n[1]} r={p.n[2]} {...ink} /> : p.at === 'box' ? <Rect key={i} x={p.n[0]} y={p.n[1]} width={p.n[2]} height={p.n[3]} rx={p.n[4]} {...ink} /> : <Path key={i} d={p.d} {...ink} />;
})}</>;
/** The line of the look: a little stronger on a small icon. */
export const loopStroke = (size: number) => (size < 18 ? 2 : 1.75);
