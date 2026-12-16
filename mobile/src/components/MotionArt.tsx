import { DUR } from '../theme/motionTokens';
// Admin artwork slots (owner-approved motion catalogue, area "Admin-uploaded graphics"). Shows the admin's uploaded
// image for a slot with its approved motion, gated by useMotion(key). Returns null when the admin hasn't uploaded art
// for the slot (or it is outside its schedule), so the caller keeps its built-in design.
import React, { useEffect, useRef } from 'react';
import { Animated, Easing, Image, ImageStyle, StyleProp } from 'react-native';
import { useMotion, useMotionArt, artUri } from '../lib/motion';

type Kind = 'fade' | 'slide' | 'float' | 'spin';
export function MotionArt({ slot, motionKey, kind, style, cover }: { /** fills its place instead of fitting inside it */ cover?: boolean; slot: string; motionKey: string; kind: Kind; style?: StyleProp<ImageStyle> }) {
  const art = useMotionArt(slot); const on = useMotion(motionKey); const v = useRef(new Animated.Value(on ? 0 : 1)).current;
  useEffect(() => {
    if (!art || !on) { v.setValue(1); return; }
    v.setValue(0);
    const a = kind === 'float' || kind === 'spin'
      ? Animated.loop(Animated.timing(v, { toValue: 1, duration: kind === 'spin' ? DUR.spin : DUR.ambient, easing: Easing.inOut(Easing.sin), useNativeDriver: true }))
      : Animated.timing(v, { toValue: 1, duration: DUR.slow, easing: Easing.out(Easing.cubic), useNativeDriver: true });
    a.start(); return () => a.stop();
  }, [art?.url, on, kind]);
  if (!art) return null;
  const uri = artUri(art.url);
  const anim = !on ? undefined
    : kind === 'fade' ? { opacity: v }
    : kind === 'slide' ? { opacity: v, transform: [{ translateX: v.interpolate({ inputRange: [0, 1], outputRange: [24, 0] }) }] }
    : kind === 'float' ? { transform: [{ translateY: v.interpolate({ inputRange: [0, 0.5, 1], outputRange: [-4, 4, -4] }) }] }
    : { transform: [{ rotate: v.interpolate({ inputRange: [0, 1], outputRange: ['0deg', '360deg'] }) }] };
  return <Animated.Image source={{ uri }} accessibilityLabel={art.alt || undefined} accessible={!!art.alt} resizeMode={cover ? 'cover' : 'contain'} style={[style as any, anim]} />;
}
