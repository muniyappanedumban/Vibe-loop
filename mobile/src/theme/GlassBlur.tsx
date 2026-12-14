// R190 glass on phones: the frosted blur behind a panel's content (expo-blur). Web blurs with CSS (skylineGlass), so nothing here.
import React from 'react';
import { Platform, StyleSheet } from 'react-native';
import { blurIntensity } from './glassMath';

export function GlassBlur({ blur }: { blur: number }) {
  if (Platform.OS === 'web') return null;
  let BlurView: any = null;
  try { BlurView = require('expo-blur').BlurView; } catch { return null; }      // a build without the package keeps the plain glass panel
  return <BlurView intensity={blurIntensity(blur)} tint="dark" style={StyleSheet.absoluteFill} pointerEvents="none" />;
}
