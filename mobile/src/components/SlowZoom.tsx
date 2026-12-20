// Slow Zoom look (R52, lib/lensFx.ts). Its own file so Lens.tsx, EditedMedia.tsx and VideoClip.tsx can all use it without a cycle.
// The wrapper fills its parent frame, which is always a sized box with overflow hidden (the feed card, post detail and editor frames),
// so the push-in stays inside the frame and its rounded corners.
import React, { useEffect, useRef } from 'react';
import { Animated, Easing, StyleSheet } from 'react-native';
import { ZOOM } from '../lib/lensFx';
import { useStillFor } from '../lib/motion';

/** Slow Zoom (R52): a gentle push-in and back, looping; still when the person asked for less motion. */
export function SlowZoom({ on, children }: { on: boolean; children: React.ReactNode }) {
  const rm = useStillFor('both.slow_zoom'); const v = useRef(new Animated.Value(0)).current;
  useEffect(() => {
    if (!on || rm) { v.setValue(0); return; }
    const loop = Animated.loop(Animated.sequence([Animated.timing(v, { toValue: 1, duration: ZOOM.ms, easing: Easing.inOut(Easing.quad), useNativeDriver: true }),
      Animated.timing(v, { toValue: 0, duration: ZOOM.ms, easing: Easing.inOut(Easing.quad), useNativeDriver: true })]), { iterations: 2 });
    loop.start(); return () => loop.stop();
  }, [on, rm, v]);
  if (!on) return <>{children}</>;
  return <Animated.View style={[StyleSheet.absoluteFill, { transform: [{ scale: v.interpolate({ inputRange: [0, 1], outputRange: [ZOOM.from, ZOOM.to] }) }] }]}>{children}</Animated.View>;
}
