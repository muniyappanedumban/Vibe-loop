// RAJI screens: the shared Card with the Skyline gap between cards (Skyline check 13 Dec: cards sat edge to edge).
// Not a new card: it is UI.tsx's Card plus a bottom margin from the Skyline spacing scale, only while Skyline is on.
import React from 'react';
import { Text as RNText, StyleSheet, type TextProps } from 'react-native';
import { Card as UICard } from '../components/UI';
import { useSkyline } from '../theme/skylineHooks';

export function Card(p: React.ComponentProps<typeof UICard>) {
  const sky = useSkyline('glow');
  return <UICard {...p} style={[...(sky ? [{ marginBottom: sky.space.md }] : []), ...(Array.isArray(p.style) ? p.style : p.style ? [p.style] : [])]} />;
}

/** React Native's Text with the Skyline typefaces (Skyline check 13 Dec: RAJI body text rendered in the system font).
 *  Headings (18 and up) take the heading face, the rest the body face; a style that names its own face keeps it. Skyline off: plain Text. */
export function Text(p: TextProps) {
  const sky = useSkyline('glow');
  if (!sky) return <RNText {...p} />;
  const f = StyleSheet.flatten(p.style) ?? {};
  return <RNText {...p} style={[p.style, f.fontFamily ? null : { fontFamily: Number(f.fontSize ?? 0) >= 18 ? sky.font.heading : sky.font.body }]} />;
}
