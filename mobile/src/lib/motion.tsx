// #103 Motion kit — one place for the app's movement. Built on React Native Animated with the native driver (60 fps,
// no extra native module). Every helper respects the system "Reduce Motion" setting: when it is on, things appear
// instantly and nothing bounces, pulses or shimmers.
import React, { useEffect, useRef, useState } from 'react';
import { AccessibilityInfo, Animated, Easing, Pressable, PressableProps, Text, TextStyle, View, ViewStyle, StyleProp, StyleSheet } from 'react-native';
import { C } from '../theme/tokens';

let reduce = false; const subs = new Set<(v: boolean) => void>();
AccessibilityInfo.isReduceMotionEnabled?.().then(v => { reduce = !!v; subs.forEach(f => f(reduce)); }).catch(() => {});
AccessibilityInfo.addEventListener?.('reduceMotionChanged', (v: boolean) => { reduce = !!v; subs.forEach(f => f(reduce)); });
export const reduceMotion = () => reduce;
export function useReduceMotion() {
  const [v, setV] = useState(reduce);
  useEffect(() => { subs.add(setV); return () => { subs.delete(setV); }; }, []);
  return v;
}
const ND = true;  // native driver for transform / opacity

/** Tappable with a springy press (scale 0.96) — use for cards, tiles and big buttons. One element, so layout styles
 *  (flex, margins, width) behave exactly like a plain Pressable. */
const APressable = Animated.createAnimatedComponent(Pressable);
export function PressScale({ children, style, scaleTo = 0.96, ...p }: Omit<PressableProps, 'style'> & { style?: StyleProp<ViewStyle>; scaleTo?: number; children?: React.ReactNode }) {
  const s = useRef(new Animated.Value(1)).current; const rm = useReduceMotion(); const f = useFocusRing();
  const to = (v: number) => { if (rm) return; Animated.spring(s, { toValue: v, useNativeDriver: ND, speed: 40, bounciness: v === 1 ? 8 : 0 }).start(); };
  return (
    <APressable {...p} {...f.props(p)} onPressIn={(e: any) => { to(scaleTo); p.onPressIn?.(e); }} onPressOut={(e: any) => { to(1); p.onPressOut?.(e); }} style={[style as any, { transform: [{ scale: s }] }]}>
      {children}{f.ring(style)}
    </APressable>
  );
}

/** TV remote (D-pad) and desktop keyboard focus: a visible ring on whatever has focus. Touch never shows it.
 *  Use on any Pressable: <Pressable {...f.props(props)}>…{f.ring(style)}</Pressable>. */
export function useFocusRing() {
  const [on, setOn] = useState(false);
  return {
    focused: on,
    props: (p: { onFocus?: any; onBlur?: any } = {}) => ({
      focusable: true,
      onFocus: (e: any) => { setOn(true); p.onFocus?.(e); },
      onBlur: (e: any) => { setOn(false); p.onBlur?.(e); },
    }),
    ring: (style?: StyleProp<ViewStyle>) => on ? <View pointerEvents="none" style={[StyleSheet.absoluteFill, { borderWidth: 3, borderColor: C.violet,
      borderRadius: ((StyleSheet.flatten(style as any) || {}) as ViewStyle).borderRadius ?? 12 }]} /> : null,
  };
}

/** Mount animation: fade + rise. `index` staggers list items (capped so long lists don't wait). */
export function FadeInUp({ children, index = 0, delay = 0, distance = 14, style }: { children: React.ReactNode; index?: number; delay?: number; distance?: number; style?: StyleProp<ViewStyle> }) {
  const rm = useReduceMotion(); const v = useRef(new Animated.Value(rm ? 1 : 0)).current;
  useEffect(() => { if (rm) { v.setValue(1); return; } Animated.timing(v, { toValue: 1, duration: 320, delay: delay + Math.min(index, 8) * 45, easing: Easing.out(Easing.cubic), useNativeDriver: ND }).start(); }, []);
  return <Animated.View style={[style, { opacity: v, transform: [{ translateY: v.interpolate({ inputRange: [0, 1], outputRange: [distance, 0] }) }] }]}>{children}</Animated.View>;
}

/** Number that counts up to `value` (formats with `format`). Instant under Reduce Motion. */
export function CountUp({ value, format = (n: number) => String(Math.round(n)), duration = 900, style }: { value: number; format?: (n: number) => string; duration?: number; style?: StyleProp<TextStyle> }) {
  const rm = useReduceMotion(); const [n, setN] = useState(rm ? value : 0); const from = useRef(0);
  useEffect(() => {
    if (rm || !Number.isFinite(value)) { setN(value); from.current = value; return; }
    const a = new Animated.Value(from.current); const id = a.addListener(({ value: x }) => setN(x));
    Animated.timing(a, { toValue: value, duration, easing: Easing.out(Easing.cubic), useNativeDriver: false }).start(() => { from.current = value; });
    return () => { a.removeListener(id); a.stopAnimation(); };
  }, [value, rm]);
  return <Text style={style}>{format(n)}</Text>;
}

/** Skeleton block with a soft pulse — use instead of spinners while content loads. */
export function Skeleton({ w = '100%', h = 16, r = 10, style }: { w?: number | `${number}%`; h?: number; r?: number; style?: StyleProp<ViewStyle> }) {
  const rm = useReduceMotion(); const v = useRef(new Animated.Value(0.55)).current;
  useEffect(() => { if (rm) return; const loop = Animated.loop(Animated.sequence([Animated.timing(v, { toValue: 1, duration: 700, useNativeDriver: ND }), Animated.timing(v, { toValue: 0.55, duration: 700, useNativeDriver: ND })])); loop.start(); return () => loop.stop(); }, [rm]);
  return <Animated.View accessibilityLabel="Loading" style={[{ width: w as any, height: h, borderRadius: r, backgroundColor: '#E3E7F0', opacity: v }, style]} />;
}
/** A card-shaped skeleton for feeds and lists. */
export function SkeletonCard({ media = true }: { media?: boolean }) {
  return (
    <View style={{ backgroundColor: C.surface, borderRadius: 22, padding: 14, marginBottom: 14, gap: 10 }}>
      <View style={{ flexDirection: 'row', alignItems: 'center', gap: 10 }}><Skeleton w={40} h={40} r={20} /><View style={{ flex: 1, gap: 6 }}><Skeleton w="50%" h={12} /><Skeleton w="30%" h={10} /></View></View>
      {media ? <Skeleton h={220} r={18} /> : null}
      <Skeleton w="80%" h={12} />
    </View>
  );
}

/** Gentle repeating pulse (e.g. an unseen story ring). */
export function Pulse({ children, active = true, style }: { children: React.ReactNode; active?: boolean; style?: StyleProp<ViewStyle> }) {
  const rm = useReduceMotion(); const v = useRef(new Animated.Value(1)).current;
  useEffect(() => { if (rm || !active) { v.setValue(1); return; } const loop = Animated.loop(Animated.sequence([Animated.timing(v, { toValue: 1.05, duration: 900, easing: Easing.inOut(Easing.quad), useNativeDriver: ND }), Animated.timing(v, { toValue: 1, duration: 900, easing: Easing.inOut(Easing.quad), useNativeDriver: ND })])); loop.start(); return () => loop.stop(); }, [rm, active]);
  return <Animated.View style={[style, { transform: [{ scale: v }] }]}>{children}</Animated.View>;
}

/** Springs in when `on` becomes true (dock tabs, badges, chips). */
export function PopIn({ on = true, children, style }: { on?: boolean; children: React.ReactNode; style?: StyleProp<ViewStyle> }) {
  const rm = useReduceMotion(); const v = useRef(new Animated.Value(on ? 1 : 0.6)).current;
  useEffect(() => { if (!on) { v.setValue(0.6); return; } if (rm) { v.setValue(1); return; } v.setValue(0.6); Animated.spring(v, { toValue: 1, useNativeDriver: ND, speed: 14, bounciness: 12 }).start(); }, [on, rm]);
  return <Animated.View style={[style, { transform: [{ scale: v }] }]}>{children}</Animated.View>;
}

/** One-off celebration: emoji burst that rises and fades (first Drop, streaks, milestones). */
export function Celebrate({ show, emoji = ['✨', '🎉', '🔥', '💫', '🥳'], onDone }: { show: boolean; emoji?: string[]; onDone?: () => void }) {
  const rm = useReduceMotion(); const parts = useRef(Array.from({ length: 10 }, () => new Animated.Value(0))).current;
  useEffect(() => {
    if (!show) return;
    if (rm) { const t = setTimeout(() => onDone?.(), 600); return () => clearTimeout(t); }
    parts.forEach(p => p.setValue(0));
    Animated.stagger(40, parts.map(p => Animated.timing(p, { toValue: 1, duration: 1100, easing: Easing.out(Easing.quad), useNativeDriver: ND }))).start(() => onDone?.());
  }, [show]);
  if (!show) return null;
  return (
    <View pointerEvents="none" style={{ position: 'absolute', left: 0, right: 0, top: 0, bottom: 0, alignItems: 'center', justifyContent: 'center' }}>
      {rm ? <Text style={{ fontSize: 48 }}>{emoji[0]}</Text> : parts.map((p, i) => {
        const x = (i - 4.5) * 22; return (
          <Animated.Text key={i} style={{ position: 'absolute', fontSize: 30, opacity: p.interpolate({ inputRange: [0, 0.7, 1], outputRange: [1, 1, 0] }),
            transform: [{ translateX: p.interpolate({ inputRange: [0, 1], outputRange: [0, x * 1.6] }) }, { translateY: p.interpolate({ inputRange: [0, 1], outputRange: [20, -160 - (i % 3) * 40] }) }, { scale: p.interpolate({ inputRange: [0, 0.2, 1], outputRange: [0.4, 1.2, 0.9] }) }] }}>{emoji[i % emoji.length]}</Animated.Text>); })}
    </View>
  );
}

/** Plain Pressable with the TV/keyboard focus ring (tab bars, list rows). `radius` shapes the ring. */
export function FocusPressable({ children, radius = 12, ...p }: PressableProps & { radius?: number; children?: React.ReactNode }) {
  const f = useFocusRing();
  return <Pressable {...p} {...f.props(p)}>{children as any}{f.ring({ borderRadius: radius })}</Pressable>;
}
