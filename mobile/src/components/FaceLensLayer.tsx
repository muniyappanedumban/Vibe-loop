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
export const faceFinderReady = (): boolean => FACE_FINDER != null;

function Shape({ lens }: { lens: LensId }) {
  switch (lens) {
    case 'shades': return <G><Rect x={2} y={10} width={42} height={30} rx={12} fill="#111" /><Rect x={56} y={10} width={42} height={30} rx={12} fill="#111" /><Rect x={42} y={18} width={16} height={5} fill="#111" /></G>;
    case 'bindi': return <Circle cx={50} cy={50} r={45} fill="#C8102E" />;
    case 'moustache': return <Path d="M50 30 C35 10 10 20 2 45 C20 40 35 45 50 40 C65 45 80 40 98 45 C90 20 65 10 50 30 Z" fill="#2B1B10" />;
    case 'crown': return <Path d="M5 90 L10 25 L30 55 L50 10 L70 55 L90 25 L95 90 Z" fill="#E0A800" stroke="#8A6400" strokeWidth={3} />;
    case 'flowerCrown': return <G>{[10, 30, 50, 70, 90].map((x, i) => <Circle key={i} cx={x} cy={60} r={12} fill={['#E83F6F', '#FFB627', '#7BC950', '#2E86AB', '#E83F6F'][i]} />)}</G>;
    case 'catEars': return <G><Path d="M5 95 L20 5 L42 80 Z" fill="#333" /><Path d="M95 95 L80 5 L58 80 Z" fill="#333" /><Path d="M14 85 L21 25 L34 78 Z" fill="#F4A6B8" /><Path d="M86 85 L79 25 L66 78 Z" fill="#F4A6B8" /></G>;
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
