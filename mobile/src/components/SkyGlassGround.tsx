// R190 Skyline glass: the ground behind every screen in glass mode, the preview's dark navy base lit by three soft colour
// glows (as radial gradients on the web; soft circles on phones, which have no radial gradient). Tokens only (skyline.ts).
import React from 'react';
import { View, StyleSheet, Platform, useWindowDimensions } from 'react-native';
import type { SkyGlass } from '../theme/skyline';
import { Fx } from '../lib/motion';

/** drift: the glows float gently (the caller passes a motion place's answer, so the admin switch and Reduce Motion stop it). Default still. */
export function SkyGlassGround({ glass, base, drift = false }: { glass: SkyGlass; base: string; drift?: boolean }) {
  const { width, height } = useWindowDimensions();
  if (Platform.OS === 'web') {
    const a = (h: string) => `rgba(${parseInt(h.slice(1, 3), 16)},${parseInt(h.slice(3, 5), 16)},${parseInt(h.slice(5, 7), 16)},${glass.alpha})`;   // the glow at its readable strength
    const bg = glass.glows.map(([c, x, y, r]) => `radial-gradient(circle at ${x}% ${y}%, ${a(c)} 0, transparent ${r}%)`).join(', ');   // gradients only: a colour is not a valid background-image layer, and with one the browser drops the whole rule (no glows)
    return <View pointerEvents="none" style={[StyleSheet.absoluteFill, { backgroundColor: base, backgroundImage: bg } as any]} />;
  }
  return (
    <View pointerEvents="none" style={[StyleSheet.absoluteFill, { backgroundColor: base, overflow: 'hidden' }]}>
      {glass.glows.map(([c, x, y, r]) => { const d = (Math.max(width, height) * r) / 50; return (
        <Fx key={c + x} on={drift} kind="float" style={{ position: 'absolute', width: d, height: d, borderRadius: d / 2, backgroundColor: c, opacity: glass.alpha, left: (width * x) / 100 - d / 2, top: (height * y) / 100 - d / 2 }}><View /></Fx>); })}
    </View>
  );
}
