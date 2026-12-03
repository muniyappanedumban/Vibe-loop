// Weather drawings in our own line style (R135 §1: no emoji). Same footprint as the text it replaced, so the 7-day strip fits.
import React from 'react';
import Svg, { Circle, G, Line, Path } from 'react-native-svg';
import { C } from '../theme/tokens';
export type Sky = 'sunny' | 'partly' | 'cloudy' | 'rainy' | 'stormy';
export const SKY_NAME: Record<string, string> = { sunny: 'Sunny', partly: 'Partly cloudy', cloudy: 'Cloudy', rainy: 'Rainy', stormy: 'Stormy' };
const CLOUD = 'M7 18h10a3.6 3.6 0 0 0 .4-7.2A5.4 5.4 0 0 0 7 9.6 4.2 4.2 0 0 0 7 18z';
export function SkyIcon({ sky, size }: { sky: string; size: number }) {
  const c = C.ink, w = { stroke: c, strokeWidth: 1.8, strokeLinecap: 'round' as const, strokeLinejoin: 'round' as const, fill: 'none' };
  const sun = (x: number, y: number, r: number) => <G>{[0, 45, 90, 135, 180, 225, 270, 315].map(a => { const t = (a * Math.PI) / 180; return <Line key={a} x1={x + Math.cos(t) * (r + 2)} y1={y + Math.sin(t) * (r + 2)} x2={x + Math.cos(t) * (r + 4)} y2={y + Math.sin(t) * (r + 4)} {...w} />; })}<Circle cx={x} cy={y} r={r} {...w} /></G>;
  const low = sky === 'rainy' || sky === 'stormy';
  return <Svg width={size} height={size} viewBox="0 0 24 24" accessibilityRole="image" accessibilityLabel={SKY_NAME[sky] ?? sky}>
    {sky === 'sunny' ? sun(12, 12, 4.6) : null}{sky === 'partly' ? sun(8, 7.5, 2.6) : null}
    {sky !== 'sunny' ? <Path d={CLOUD} {...w} fill={C.surface} transform={low ? 'translate(0,-4)' : undefined} /> : null}
    {sky === 'rainy' ? [8, 12, 16].map(x => <Line key={x} x1={x} y1={17} x2={x - 1.5} y2={21} {...w} />) : null}
    {sky === 'stormy' ? <Path d="M12.5 15.5 10 19h3.5L11 22.5" {...w} /> : null}
  </Svg>;
}
