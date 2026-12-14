// The strip behind the phone's clock and icons, so a scrolled page never runs under them. Solid in light and dark.
// In Skyline glass it fades out below the clock instead of ending in a hard line (vibeloop9, phone check 13 Dec).
import React from 'react';
import { View } from 'react-native';
import { LinearGradient } from 'expo-linear-gradient';
import { useSkyline } from '../theme/skylineHooks';

const FADE = 18;
export function StatusVeil({ top, color, side }: { top: number; color: string; side: 'glow' | 'hush' }) {
  const sky = useSkyline(side);
  if (top <= 0) return null;
  if (!sky?.glass) return <View pointerEvents="none" style={{ position: 'absolute', left: 0, right: 0, top: 0, height: top, backgroundColor: color }} />;
  const bg = sky.c.bg;
  return <LinearGradient pointerEvents="none" colors={[bg, bg + 'D9', bg + '00']} locations={[0, top / (top + FADE), 1]} style={{ position: 'absolute', left: 0, right: 0, top: 0, height: top + FADE }} />;
}
