// R72 (vibeloop4): a row that slides left to show one action behind it (built-in PanResponder; no package). Used by the Ring Log's
// "Call back" (features.callLogSwipe, OFF). The action stays reachable without swiping: the row's own tap does the same, and screen
// readers get it as an accessibility action. Under Reduce Motion the row moves without the spring.
import React, { useRef } from 'react';
import { Animated, PanResponder, Pressable, Text, View } from 'react-native';
import { useStillFor } from '../lib/motion';
export const REVEAL_W = 104;
/** Pure: where a released drag settles (0 = closed, -REVEAL_W = open). */
export const settleAt = (dx: number, wasOpen: boolean) => { const x = (wasOpen ? -REVEAL_W : 0) + dx; return x < -REVEAL_W / 2 ? -REVEAL_W : 0; };
export function SwipeReveal({ animate, label, color, onAction, children }: { animate: boolean; label: string; color: string; onAction: () => void; children: React.ReactNode }) {
  const still = useStillFor('both.swipe_reveal'); const x = useRef(new Animated.Value(0)).current; const open = useRef(false);
  const to = (v: number) => { open.current = v !== 0; animate && !still ? Animated.spring(x, { toValue: v, useNativeDriver: true, bounciness: 4 }).start() : x.setValue(v); };
  const pan = useRef(PanResponder.create({
    onMoveShouldSetPanResponder: (_, g) => Math.abs(g.dx) > 12 && Math.abs(g.dx) > Math.abs(g.dy) * 2,
    onPanResponderMove: (_, g) => x.setValue(Math.max(-REVEAL_W, Math.min(0, (open.current ? -REVEAL_W : 0) + g.dx))),
    onPanResponderRelease: (_, g) => to(settleAt(g.dx, open.current)), onPanResponderTerminate: () => to(open.current ? -REVEAL_W : 0),
  })).current;
  return <View style={{ overflow: 'hidden' }} accessibilityActions={[{ name: 'activate', label }]} onAccessibilityAction={() => onAction()}>
    <Animated.View style={{ position: 'absolute', right: 0, top: 0, bottom: 0, width: REVEAL_W, opacity: x.interpolate({ inputRange: [-8, 0], outputRange: [1, 0], extrapolate: 'clamp' }) }}>{/* drawn only while pulled: it showed through the call list's clear rows */}
      <Pressable onPress={() => { to(0); onAction(); }} accessibilityRole="button" accessibilityLabel={label} style={{ flex: 1, backgroundColor: color, alignItems: 'center', justifyContent: 'center' }}>
        <Text style={{ color: '#fff', fontWeight: '700' }}>{label}</Text></Pressable></Animated.View>
    <Animated.View {...pan.panHandlers} style={{ transform: [{ translateX: x }] }}>{children}</Animated.View>
  </View>;
}
