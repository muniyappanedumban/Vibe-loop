/* Face lenses: draws the chosen lens on each face the phone found. The face finder is a package that is not in the app until
   the owner approves it in tab vibeloop4; until then faceFinderReady() is false and the camera shows a plain note instead.
   Strict OFF: nothing renders unless features.faceLenses and the lens's own switch are exactly true. Drawn shapes only (no images). */
import React from 'react';
import { useShallow } from 'zustand/react/shallow';
import { View, Text } from 'react-native';
import Svg, { Circle, Path, Rect, Ellipse, G } from 'react-native-svg';
import { useConfig, t as $t } from '../lib/config';
import { offered, place, type Face, type LensId } from '../lib/faceLens';
import { T } from '../theme/tokens';

/** The approved face-detection package, wired here in ONE place once the owner says yes in tab vibeloop4
    (prepared, not installed: react-native-vision-camera 5.2.5 + react-native-vision-camera-face-detector 2.1.0, ML Kit on the device; a static require of a missing package would break the app build). Until then: null, and lenses say "not on this phone". */
const FACE_FINDER: unknown = require('react-native-vision-camera-face-detector');   // owner's yes 5 Dec (tab vibeloop4), installed on vl4-packages
export const faceFinderReady = (): boolean => !!(FACE_FINDER as { createImageFaceDetector?: unknown } | null)?.createImageFaceDetector;   // an empty file on the web

function Shape({ lens }: { lens: LensId }) {
  switch (lens) {
    case 'shades': return <G><Rect x={2} y={10} width={42} height={30} rx={12} fill="#111" /><Rect x={56} y={10} width={42} height={30} rx={12} fill="#111" /><Rect x={42} y={18} width={16} height={5} fill="#111" /></G>;
    case 'bindi': return <Circle cx={50} cy={50} r={45} fill="#C8102E" />;
    case 'moustache': return <Path d="M50 30 C35 10 10 20 2 45 C20 40 35 45 50 40 C65 45 80 40 98 45 C90 20 65 10 50 30 Z" fill="#2B1B10" />;
    case 'crown': return <Path d="M5 90 L10 25 L30 55 L50 10 L70 55 L90 25 L95 90 Z" fill="#E0A800" stroke="#8A6400" strokeWidth={3} />;
    case 'flowerCrown': return <G>{[10, 30, 50, 70, 90].map((x, i) => <Circle key={i} cx={x} cy={60} r={12} fill={['#E83F6F', '#FFB627', '#7BC950', '#2E86AB', '#E83F6F'][i]} />)}</G>;
    case 'catEars': return <G><Path d="M5 95 L20 5 L42 80 Z" fill="#333" /><Path d="M95 95 L80 5 L58 80 Z" fill="#333" /><Path d="M14 85 L21 25 L34 78 Z" fill="#F4A6B8" /><Path d="M86 85 L79 25 L66 78 Z" fill="#F4A6B8" /></G>;
    case 'laceMask': return <G><Path d="M2 45 C8 15 35 10 50 30 C65 10 92 15 98 45 C92 75 68 80 50 62 C32 80 8 75 2 45 Z" fill="#C9A227" opacity={0.92} />
      <Ellipse cx={28} cy={45} rx={13} ry={10} fill="#000" opacity={0.9} /><Ellipse cx={72} cy={45} rx={13} ry={10} fill="#000" opacity={0.9} />
      {[12, 24, 38, 50, 62, 76, 88].map((x, i) => <Circle key={i} cx={x} cy={i % 2 ? 22 : 70} r={3} fill="#F5E6C8" />)}<Path d="M50 10 L54 24 L50 30 L46 24 Z" fill="#E7D7FF" /></G>;
    case 'sugarSkull': return <G><Circle cx={30} cy={40} r={14} fill="none" stroke="#1B1B1B" strokeWidth={5} /><Circle cx={70} cy={40} r={14} fill="none" stroke="#1B1B1B" strokeWidth={5} />
      {[0, 1, 2, 3, 4, 5, 6, 7].map(i => <Circle key={i} cx={30 + 18 * Math.cos(i * Math.PI / 4)} cy={40 + 18 * Math.sin(i * Math.PI / 4)} r={2.5} fill="#C8102E" />)}
      {[0, 1, 2, 3, 4, 5, 6, 7].map(i => <Circle key={'r' + i} cx={70 + 18 * Math.cos(i * Math.PI / 4)} cy={40 + 18 * Math.sin(i * Math.PI / 4)} r={2.5} fill="#2E86AB" />)}
      <Path d="M44 58 L50 50 L56 58 Z" fill="#1B1B1B" /><Path d="M32 74 L68 74" stroke="#1B1B1B" strokeWidth={2} />{[36, 42, 48, 54, 60, 66].map(x => <Path key={x} d={`M${x} 70 L${x} 78`} stroke="#1B1B1B" strokeWidth={1.5} />)}
      <Path d="M50 6 L53 14 L50 20 L47 14 Z" fill="#E83F6F" /></G>;
    case 'roseCrown': return <G>{[8, 24, 40, 56, 72, 88].map((x, i) => <G key={i}><Circle cx={x} cy={58 - (i % 2) * 10} r={12} fill={i % 2 ? '#B87333' : '#D4A017'} /><Circle cx={x} cy={58 - (i % 2) * 10} r={7} fill="none" stroke="#7A4A12" strokeWidth={2} /><Circle cx={x} cy={58 - (i % 2) * 10} r={3} fill="#7A4A12" /></G>)}</G>;
    case 'tiger': return <G opacity={0.85}>{[[6, 30, 22, 36], [6, 50, 24, 50], [94, 30, 78, 36], [94, 50, 76, 50], [40, 4, 46, 18], [60, 4, 54, 18], [50, 2, 50, 16]].map(([a, b, c, d], i) => <Path key={i} d={`M${a} ${b} Q${(a + c) / 2} ${(b + d) / 2 - 6} ${c} ${d}`} stroke="#1B1B1B" strokeWidth={4} fill="none" strokeLinecap="round" />)}
      <Ellipse cx={50} cy={62} rx={7} ry={5} fill="#2B1B10" /><Path d="M14 66 L34 64 M14 72 L34 70 M86 66 L66 64 M86 72 L66 70" stroke="#FFF" strokeWidth={1.5} /></G>;
    case 'halo': return <Ellipse cx={50} cy={50} rx={46} ry={30} fill="none" stroke="#FFD54A" strokeWidth={12} />;
    case 'stars': return <G>{[[20, 60], [50, 30], [80, 60]].map(([x, y], i) => <Path key={i} d={`M${x} ${y - 14} L${x + 4} ${y - 4} L${x + 14} ${y - 4} L${x + 6} ${y + 3} L${x + 9} ${y + 14} L${x} ${y + 7} L${x - 9} ${y + 14} L${x - 6} ${y + 3} L${x - 14} ${y - 4} L${x - 4} ${y - 4} Z`} fill="#FFD54A" />)}</G>;
  }
}

export function FaceLensLayer({ lens, faces }: { lens: LensId | null; faces: Face[] }) {
  const have = useConfig(useShallow(s => offered(s.cfg.features)));
  if (!lens || !have.includes(lens)) return null;
  if (!faceFinderReady()) return <View pointerEvents="none" style={{ position: 'absolute', left: 0, right: 0, bottom: 24, alignItems: 'center' }}>
    <Text style={[T.small, { color: '#fff', backgroundColor: 'rgba(0,0,0,0.5)', paddingHorizontal: 10, paddingVertical: 4, borderRadius: 10 }]}>{$t("app.components.FaceLensLayer.not_on_this_phone", "Face tints aren't available on this phone yet.")}</Text></View>;
  return <View pointerEvents="none" style={{ position: 'absolute', left: 0, top: 0, right: 0, bottom: 0 }}>
    {faces.map((f, i) => { const p = place(lens, f);
      return <View key={i} style={{ position: 'absolute', left: p.x, top: p.y, width: p.width, height: p.height, transform: [{ rotate: `${p.rotate}deg` }] }}>
        <Svg width="100%" height="100%" viewBox="0 0 100 100" preserveAspectRatio="none"><Shape lens={lens} /></Svg></View>; })}
  </View>;
}
