// R190 Skyline glass: the ground behind every screen in glass mode, the preview's dark navy base lit by three soft colour
// glows (radial gradients: CSS on the web, SVG on phones). Tokens only (skyline.ts).
import React, { createContext, useContext } from 'react';
import { View, StyleSheet, Platform, useWindowDimensions } from 'react-native';
import type { SkyGlass } from '../theme/skyline';
import { Fx } from '../lib/motion';

/** On a computer a page sits in a centred column (chat/WebDesk.tsx): the free space on each side, in px, so the glows fill the window and don't stop in a hard line. */
export const GroundRoom = createContext(0);
/** drift: the glows float gently (the caller passes a motion place's answer, so the admin switch and Reduce Motion stop it). Default still. */
export function SkyGlassGround({ glass, base, drift = false }: { glass: SkyGlass; base: string; drift?: boolean }) {
  const { width, height } = useWindowDimensions(); const room = useContext(GroundRoom);
  if (Platform.OS === 'web') {
    const a = (h: string) => `rgba(${parseInt(h.slice(1, 3), 16)},${parseInt(h.slice(3, 5), 16)},${parseInt(h.slice(5, 7), 16)},${glass.alpha})`;   // the glow at its readable strength
    const bg = glass.glows.map(([c, x, y, r]) => `radial-gradient(circle at ${x}% ${y}%, ${a(c)} 0, transparent ${r}%)`).join(', ');   // gradients only: a colour is not a valid background-image layer, and with one the browser drops the whole rule (no glows)
    return <View pointerEvents="none" style={[StyleSheet.absoluteFill, { backgroundColor: base, backgroundImage: bg } as any, room ? { left: -room, right: -room } : null]} />;
  }
  // Phones: each glow is a circle that fades to nothing at its rim (an SVG radial gradient), as the web's radial-gradient does. A flat
  // circle showed its rim as a hard line across short pages (vibeloop9, iOS, 13 Dec).
  let Svg: any = null, Defs: any, RadialGradient: any, Stop: any, Circle: any;
  try { ({ default: Svg, Defs, RadialGradient, Stop, Circle } = require('react-native-svg')); } catch { Svg = null; }
  return (
    <View pointerEvents="none" style={[StyleSheet.absoluteFill, { backgroundColor: base, overflow: 'hidden' }]}>
      {glass.glows.map(([c, x, y, r], i) => { const d = (Math.max(width, height) * r) / 50; return (
        <Fx key={c + x} on={drift} kind="float" style={{ position: 'absolute', width: d, height: d, left: (width * x) / 100 - d / 2, top: (height * y) / 100 - d / 2 }}>
          {Svg ? <Svg width={d} height={d}><Defs><RadialGradient id={`g${i}`} cx="50%" cy="50%" r="50%"><Stop offset="0" stopColor={c} stopOpacity={glass.alpha} /><Stop offset="1" stopColor={c} stopOpacity={0} /></RadialGradient></Defs><Circle cx={d / 2} cy={d / 2} r={d / 2} fill={`url(#g${i})`} /></Svg>
            : <View style={{ width: d, height: d, borderRadius: d / 2, backgroundColor: c, opacity: glass.alpha * 0.5 }} />}
        </Fx>); })}
    </View>
  );
}
