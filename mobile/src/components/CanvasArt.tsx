// Small drawings for photos and Blinks, drawn for VibeLoop in this file: no downloads, no traced art (docs/registers/ART_LICENCES.md).
import React from 'react';
import Svg, { Circle, Ellipse, G, Line, Path, Polygon, Rect } from 'react-native-svg';
import type { ArtKey } from '../lib/layers';

const petals = (n: number, r: number, rx: number, ry: number, fill: string) => Array.from({ length: n }, (_, i) => <Ellipse key={i} cx={50} cy={50 - r} rx={rx} ry={ry} fill={fill} transform={`rotate(${(360 / n) * i} 50 50)`} />);
const DRAW: Record<ArtKey, React.ReactNode> = {
  marigold: <G>{petals(14, 30, 8, 14, '#F08A00')}{petals(11, 19, 7, 11, '#FFB000')}{petals(8, 10, 5, 8, '#FFD24A')}<Circle cx={50} cy={50} r={6} fill="#C96A00" /></G>,
  diya: <G><Path d="M50 12 C62 30 58 40 50 44 C42 40 38 30 50 12Z" fill="#FFB000" /><Path d="M50 24 C56 33 54 39 50 41 C46 39 44 33 50 24Z" fill="#FFF0B0" /><Path d="M12 52 H88 C86 76 70 86 50 86 C30 86 14 76 12 52Z" fill="#B5522B" /><Ellipse cx={50} cy={52} rx={38} ry={7} fill="#7A3217" /><Circle cx={32} cy={68} r={3} fill="#FFD24A" /><Circle cx={50} cy={72} r={3} fill="#FFD24A" /><Circle cx={68} cy={68} r={3} fill="#FFD24A" /></G>,
  kolam: <G stroke="#FFFFFF" strokeWidth={3} fill="none"><Path d="M50 8 C70 28 72 30 92 50 C72 70 70 72 50 92 C30 72 28 70 8 50 C28 30 30 28 50 8Z" /><Path d="M50 22 C78 22 78 78 50 78 C22 78 22 22 50 22Z" /><Path d="M22 50 C22 22 78 22 78 50 C78 78 22 78 22 50Z" />{[[50, 50], [50, 32], [50, 68], [32, 50], [68, 50]].map(([x, y]) => <Circle key={`${x}-${y}`} cx={x} cy={y} r={2.6} fill="#FFFFFF" />)}</G>,
  lotus: <G><Path d="M50 18 C64 38 64 62 50 78 C36 62 36 38 50 18Z" fill="#F7A8C4" /><Path d="M24 32 C46 42 52 62 50 80 C32 76 22 56 24 32Z" fill="#EE7FA8" /><Path d="M76 32 C54 42 48 62 50 80 C68 76 78 56 76 32Z" fill="#EE7FA8" /><Path d="M6 54 C28 52 44 64 50 82 C28 86 12 74 6 54Z" fill="#DC5D8E" /><Path d="M94 54 C72 52 56 64 50 82 C72 86 88 74 94 54Z" fill="#DC5D8E" /></G>,
  kite: <G><Polygon points="50,6 82,38 50,78 18,38" fill="#1FA2A6" /><Polygon points="50,6 82,38 50,38" fill="#FFB000" /><Polygon points="50,78 18,38 50,38" fill="#E4572E" /><Line x1={50} y1={6} x2={50} y2={78} stroke="#0E1838" strokeWidth={2} /><Path d="M50 78 C56 84 44 88 50 98" stroke="#0E1838" strokeWidth={2} fill="none" /></G>,
  chai: <G><Path d="M26 34 H74 L68 88 H32Z" fill="#EAF2F5" opacity={0.9} /><Path d="M28.5 48 H71.5 L67.5 86 H32.5Z" fill="#B5713A" /><Path d="M40 26 C34 18 46 14 40 6 M56 26 C50 18 62 14 56 6" stroke="#FFFFFF" strokeWidth={3} fill="none" strokeLinecap="round" /></G>,
  rain: <G><Path d="M26 48 C8 48 10 24 30 26 C34 6 66 8 68 26 C90 24 92 48 74 48Z" fill="#DDE7F5" />{[[28, 58], [46, 62], [64, 58], [36, 76], [56, 78], [74, 74]].map(([x, y]) => <Line key={`${x}-${y}`} x1={x} y1={y} x2={x - 5} y2={y + 13} stroke="#4C9BE8" strokeWidth={4} strokeLinecap="round" />)}</G>,
  star: <G><Polygon points="50,6 61,38 95,38 67,58 78,92 50,71 22,92 33,58 5,38 39,38" fill="#FFD24A" /><Rect x={48} y={48} width={4} height={4} fill="#FFF6D6" /></G>,
};
export function CanvasArt({ art, size }: { art: string; size: number }) {
  const d = Object.prototype.hasOwnProperty.call(DRAW, art) ? DRAW[art as ArtKey] : null;
  return d ? <Svg width={size} height={size} viewBox="0 0 100 100">{d}</Svg> : null;
}
