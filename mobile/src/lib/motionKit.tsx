import { num } from './locale';
import { vfs, vsp } from '../theme/tokens';
import { linkInk } from './linkInk';
import { t as $t, useSwitch } from './config';
import { StepRow } from '../components/StepRow';
import { noGreen } from '../theme/skylineTheme';
import { DUR } from '../theme/motionTokens';
// Motion kit for the owner-approved 266-place plan (vibeloop6 lanes: Profile & creator, Discover & search, Kiosk, Money).
// Every wrapper takes `motionKey` (a catalogue key, checked by scripts/check-motion-keys.mjs) and renders STATIC content when
// useMotion(motionKey) is false (admin master/area/place off, or the phone's Reduce Motion). React Native Animated only —
// no new native dependency. Payment confirm/fail stay status-only (a clear stamp or shake, no confetti).
import React, { useEffect, useRef } from 'react';
import { Animated, Easing, Pressable, StyleProp, ViewStyle, TextStyle, Text, View } from 'react-native';
import { useMotion } from './motion';
import { C } from '../theme/tokens';

const ND = true; // useNativeDriver for transform/opacity
type Base = { motionKey: string; children?: React.ReactNode; style?: StyleProp<ViewStyle> };

/** Fade up in order (search results, grid tiles, explore mosaic). */
function RiseToday({ motionKey, index = 0, children, style }: Base & { index?: number }) {
  const on = useMotion(motionKey); const v = useRef(new Animated.Value(on ? 0 : 1)).current;
  useEffect(() => { if (on) Animated.timing(v, { toValue: 1, duration: DUR.base, delay: Math.min(index, 12) * 45, easing: Easing.out(Easing.cubic), useNativeDriver: ND }).start(); }, [on]);  // eslint-disable-line react-hooks/exhaustive-deps
  if (!on) return <View style={style}>{children}</View>;
  return <Animated.View style={[style, { opacity: v, transform: [{ translateY: v.interpolate({ inputRange: [0, 1], outputRange: [12, 0] }) }] }]}>{children}</Animated.View>;
}

/** Scale pop whenever `trigger` changes (chips picked, cart badge count, pinned pin, tick morph). */
function PopToday({ motionKey, trigger, children, style }: Base & { trigger?: unknown }) {
  const on = useMotion(motionKey); const v = useRef(new Animated.Value(1)).current; const first = useRef(true);
  useEffect(() => { if (first.current) { first.current = false; return; } if (on) Animated.sequence([Animated.timing(v, { toValue: 1.18, duration: DUR.flick, useNativeDriver: ND }), Animated.spring(v, { toValue: 1, friction: 4, useNativeDriver: ND })]).start(); }, [trigger]);  // eslint-disable-line react-hooks/exhaustive-deps
  return <Animated.View style={[style, on ? { transform: [{ scale: v }] } : null]}>{children}</Animated.View>;
}

/** Drop in from above (map pin, item into bag, pin on a pinned post). */
function DropToday({ motionKey, children, style }: Base) {
  const on = useMotion(motionKey); const v = useRef(new Animated.Value(on ? 0 : 1)).current;
  useEffect(() => { if (on) Animated.spring(v, { toValue: 1, friction: 5, tension: 80, useNativeDriver: ND }).start(); }, [on]);  // eslint-disable-line react-hooks/exhaustive-deps
  if (!on) return <View style={style}>{children}</View>;
  return <Animated.View style={[style, { opacity: v, transform: [{ translateY: v.interpolate({ inputRange: [0, 1], outputRange: [-18, 0] }) }] }]}>{children}</Animated.View>;
}

/** Status shake — payment failed. Runs once per `trigger`. */
function ShakeToday({ motionKey, trigger, children, style }: Base & { trigger?: unknown }) {
  const on = useMotion(motionKey); const v = useRef(new Animated.Value(0)).current;
  useEffect(() => { if (on && trigger) Animated.sequence([-8, 8, -6, 6, -3, 0].map(x => Animated.timing(v, { toValue: x, duration: DUR.tick, useNativeDriver: ND }))).start(); }, [trigger]);  // eslint-disable-line react-hooks/exhaustive-deps
  return <Animated.View style={[style, on ? { transform: [{ translateX: v }] } : null]}>{children}</Animated.View>;
}

/** Status stamp — ₹ tick on payment confirmed (scales down into place once). */
function StampToday({ motionKey, children, style }: Base) {
  const on = useMotion(motionKey); const v = useRef(new Animated.Value(on ? 0 : 1)).current;
  useEffect(() => { if (on) Animated.spring(v, { toValue: 1, friction: 6, tension: 120, useNativeDriver: ND }).start(); }, [on]);  // eslint-disable-line react-hooks/exhaustive-deps
  if (!on) return <View style={style}>{children}</View>;
  return <Animated.View style={[style, { opacity: v, transform: [{ scale: v.interpolate({ inputRange: [0, 1], outputRange: [1.6, 1] }) }] }]}>{children}</Animated.View>;
}

/** Card flip in (Creator Passport, earnings coin). */
function FlipInToday({ motionKey, children, style }: Base) {
  const on = useMotion(motionKey); const v = useRef(new Animated.Value(on ? 0 : 1)).current;
  useEffect(() => { if (on) Animated.timing(v, { toValue: 1, duration: DUR.emphasis, easing: Easing.out(Easing.back(1.2)), useNativeDriver: ND }).start(); }, [on]);  // eslint-disable-line react-hooks/exhaustive-deps
  if (!on) return <View style={style}>{children}</View>;
  return <Animated.View style={[style, { opacity: v, transform: [{ perspective: 800 }, { rotateY: v.interpolate({ inputRange: [0, 1], outputRange: ['90deg', '0deg'] }) }] }]}>{children}</Animated.View>;
}

/** Shine / glint — verified badge, subscription badge, trending flame flicker (gentle opacity loop, a few times). */
function ShineToday({ motionKey, children, style, loops = 3 }: Base & { loops?: number }) {
  const on = useMotion(motionKey); const v = useRef(new Animated.Value(1)).current;
  useEffect(() => { if (!on) return; const a = Animated.loop(Animated.sequence([Animated.timing(v, { toValue: 0.55, duration: DUR.settle, useNativeDriver: ND }), Animated.timing(v, { toValue: 1, duration: DUR.settle, useNativeDriver: ND })]), { iterations: loops }); a.start(); return () => a.stop(); }, [on]);  // eslint-disable-line react-hooks/exhaustive-deps
  return <Animated.View style={[style, on ? { opacity: v } : null]}>{children}</Animated.View>;
}

/** Swing (price tag) — a small pendulum once on mount. */
function SwingToday({ motionKey, children, style }: Base) {
  const on = useMotion(motionKey); const v = useRef(new Animated.Value(0)).current;
  useEffect(() => { if (on) Animated.sequence([10, -7, 4, -2, 0].map(x => Animated.timing(v, { toValue: x, duration: DUR.micro, useNativeDriver: ND }))).start(); }, [on]);  // eslint-disable-line react-hooks/exhaustive-deps
  return <Animated.View style={[style, on ? { transform: [{ rotate: v.interpolate({ inputRange: [-10, 10], outputRange: ['-10deg', '10deg'] }) }] } : null]}>{children}</Animated.View>;
}

/** Sheet rises (checkout open) / paper prints down (receipt). */
function SlideToday({ motionKey, from = 'bottom', children, style }: Base & { from?: 'bottom' | 'top' }) {
  const on = useMotion(motionKey); const v = useRef(new Animated.Value(on ? 0 : 1)).current;
  useEffect(() => { if (on) Animated.timing(v, { toValue: 1, duration: DUR.settle, easing: Easing.out(Easing.cubic), useNativeDriver: ND }).start(); }, [on]);  // eslint-disable-line react-hooks/exhaustive-deps
  if (!on) return <View style={style}>{children}</View>;
  return <Animated.View style={[style, { opacity: v, transform: [{ translateY: v.interpolate({ inputRange: [0, 1], outputRange: [from === 'bottom' ? 40 : -40, 0] }) }] }]}>{children}</Animated.View>;
}

/** Steps light up (refund / order status): renders labels; reached steps light one after another. */
export function Steps({ motionKey, steps, reached, style }: { motionKey: string; steps: string[]; reached: number; style?: StyleProp<ViewStyle> }) {
  const loop = useSwitch('loopLook');
  const on = useMotion(motionKey); const vs = useRef(steps.map(() => new Animated.Value(on ? 0 : 1))).current;
  useEffect(() => { if (on) Animated.stagger(160, vs.slice(0, reached + 1).map(v => Animated.timing(v, { toValue: 1, duration: DUR.quick, useNativeDriver: ND }))).start(); }, [on, reached]);  // eslint-disable-line react-hooks/exhaustive-deps
  if (loop) return <View accessible accessibilityLabel={`Status: ${steps[reached] ?? ''}`} style={style}><StepRow steps={steps} reached={reached} /></View>;
  return (
    <View style={[{ flexDirection: 'row', gap: 6, flexWrap: 'wrap' }, style]} accessibilityLabel={`Status: ${steps[reached] ?? ''}`}>
      {steps.map((s, i) => <Animated.View key={s} style={{ opacity: i <= reached ? vs[i] : 0.35, paddingHorizontal: vsp(10), paddingVertical: vsp(4), borderRadius: 999, backgroundColor: i <= reached ? noGreen('#127a46') : '#8884' }}>
        <Text style={{ color: i <= reached ? '#fff' : '#555', fontWeight: '700', fontSize: vfs(12) }}>{s}</Text></Animated.View>)}
    </View>
  );
}

/** Ripple ring on press (avatar tap). Wraps a Pressable. */
export function RipplePress({ motionKey, onPress, children, style, size = 72 }: Base & { onPress?: () => void; size?: number }) {
  const on = useMotion(motionKey); const v = useRef(new Animated.Value(1)).current;   // 1 = finished: no ring until the first tap
  const go = () => { if (on) { v.setValue(0); Animated.timing(v, { toValue: 1, duration: DUR.slow, useNativeDriver: ND }).start(); } onPress?.(); };
  return (
    <Pressable onPress={go} style={style} accessibilityRole="button">
      {on ? <Animated.View pointerEvents="none" style={{ position: 'absolute', width: size, height: size, borderRadius: size / 2, borderWidth: 2, borderColor: '#7b3fe4',
        opacity: v.interpolate({ inputRange: [0, 1], outputRange: [0.7, 0] }), transform: [{ scale: v.interpolate({ inputRange: [0, 1], outputRange: [1, 1.5] }) }] }} /> : null}
      {children}
    </Pressable>
  );
}

/** Count-up number (stats, credits balance) — static number when off. */
export function CountText({ motionKey, value, format = (n: number) => num(Math.round(n)), style, fit }: { motionKey: string; value: number; format?: (n: number) => string; style?: StyleProp<TextStyle>; fit?: boolean }) {
  const on = useMotion(motionKey); const v = useRef(new Animated.Value(on ? 0 : value)).current; const [shown, setShown] = React.useState(on ? 0 : value);
  useEffect(() => { if (!on) { setShown(value); return; } const id = v.addListener(({ value: x }) => setShown(x)); Animated.timing(v, { toValue: value, duration: DUR.calm, easing: Easing.out(Easing.cubic), useNativeDriver: false }).start(); return () => v.removeListener(id); }, [on, value]);  // eslint-disable-line react-hooks/exhaustive-deps
  return <Text style={style} {...(fit ? { numberOfLines: 1, adjustsFontSizeToFit: true } : null)} accessibilityLabel={format(value)}>{format(shown)}</Text>;
}

/** Spinner in a rupee ring (paying). Static ₹ ring when off. */
export function RupeeSpinner({ motionKey, size = 44 }: { motionKey: string; size?: number }) {
  const on = useMotion(motionKey); const v = useRef(new Animated.Value(0)).current;
  useEffect(() => { if (!on) return; const a = Animated.loop(Animated.timing(v, { toValue: 1, duration: DUR.long, easing: Easing.linear, useNativeDriver: ND })); a.start(); return () => a.stop(); }, [on]);  // eslint-disable-line react-hooks/exhaustive-deps
  return (
    <View style={{ width: size, height: size, alignItems: 'center', justifyContent: 'center' }} accessibilityLabel={$t("app.lib.motionKit.paying", "Paying")}>
      <Animated.View style={{ position: 'absolute', width: size, height: size, borderRadius: size / 2, borderWidth: 3, borderColor: C.line, borderTopColor: C.violet,
        transform: on ? [{ rotate: v.interpolate({ inputRange: [0, 1], outputRange: ['0deg', '360deg'] }) }] : [] }} />
      <Text style={{ fontWeight: '800', fontSize: size * 0.38, color: linkInk() }}>₹</Text>
    </View>
  );
}

/** Old price strikes through, new price fades in. */
export function PriceChange({ motionKey, oldText, newText, style }: { motionKey: string; oldText: string; newText: string; style?: StyleProp<TextStyle> }) {
  const on = useMotion(motionKey); const v = useRef(new Animated.Value(on ? 0 : 1)).current;
  useEffect(() => { if (on) Animated.timing(v, { toValue: 1, duration: DUR.slow, useNativeDriver: false }).start(); }, [on]);  // eslint-disable-line react-hooks/exhaustive-deps
  return (
    <View style={{ flexDirection: 'row', alignItems: 'center', gap: 8 }}>
      <View><Text style={[style, { opacity: 0.6 }]}>{oldText}</Text>
        <Animated.View style={{ position: 'absolute', left: 0, top: '50%', height: 2, backgroundColor: '#b3261e', width: v.interpolate({ inputRange: [0, 1], outputRange: ['0%', '100%'] }) }} /></View>
      <Animated.Text style={[style, { fontWeight: '800', opacity: v }]}>{newText}</Animated.Text>
    </View>
  );
}

/** Slow settle (cover photo): a gentle 1.08 → 1 zoom on open — the "parallax" place without a scroll listener. Default OFF in the plan. */
function SettleToday({ motionKey, children, style }: Base) {
  const on = useMotion(motionKey); const v = useRef(new Animated.Value(on ? 0 : 1)).current;
  useEffect(() => { if (on) Animated.timing(v, { toValue: 1, duration: DUR.story, easing: Easing.out(Easing.quad), useNativeDriver: ND }).start(); }, [on]);  // eslint-disable-line react-hooks/exhaustive-deps
  if (!on) return <View style={style}>{children}</View>;
  return <Animated.View style={[style, { transform: [{ scale: v.interpolate({ inputRange: [0, 1], outputRange: [1.08, 1] }) }] }]}>{children}</Animated.View>;
}

// ---------------- Effects engine (owner yes 26 Dec) ----------------
// Admin can set, per motion place, which effect and preset plays there (config motion.effects.places; effectsEngine and the place's side ON).
// Nothing set, or anything off = today's movement below, unchanged. The effect follows the same rules (lib/effectsKit.tsx useEffectFor).
import { EffectPlay, useEffectFor } from './effectsKit';
type Keyed = Base & { trigger?: unknown; index?: number };
function withEffect<P extends Keyed>(Today: (p: P) => React.ReactElement | null, onChange: boolean) {
  return function Effected(p: P) {
    const play = useEffectFor(p.motionKey);
    return play ? <EffectPlay play={play} trigger={p.trigger} changesOnly={onChange} delay={Math.min(p.index ?? 0, 12) * 45} style={p.style}>{p.children}</EffectPlay> : <Today {...p} />;
  };
}
export const Rise = withEffect(RiseToday, false);
export const Pop = withEffect(PopToday, true);
export const Drop = withEffect(DropToday, false);
export const Shake = withEffect(ShakeToday, true);
export const Stamp = withEffect(StampToday, false);
export const FlipIn = withEffect(FlipInToday, false);
export const Shine = withEffect(ShineToday, false);
export const Swing = withEffect(SwingToday, false);
export const Slide = withEffect(SlideToday, false);
export const Settle = withEffect(SettleToday, false);

// ---------------- R72 (owner-confirmed 300 app motions, vibeloop4) ----------------
// One wrapper for every R72 place: Mo with a literal R72 catalogue key and an optional trigger. The key's effect and trigger come from lib/r72Kinds
// (from the owner's proposal). "appear" plays on mount; tap/success/type/… play when `trigger` changes (never on mount).
// OFF (the default for every R72 key), Reduce Motion or an unknown key → children render still (same element type, no remount).
import { Fx } from './motion';
import { R72 } from './r72Kinds';
type MoProps = Base & { trigger?: unknown; /** it is mounted BY the tap or the typing: the first one plays too */ now?: boolean };
export function Mo(p: MoProps) {
  const play = useEffectFor(p.motionKey); const r = R72[p.motionKey];      // effects engine: the admin's effect for this place, else today's
  return play ? <EffectPlay play={play} trigger={p.trigger} changesOnly={!(p.now || !r || r[1] === 'appear')} style={p.style}>{p.children}</EffectPlay> : <MoToday {...p} />;
}
function MoToday({ motionKey, trigger, now = false, children, style }: MoProps) {
  const on = useMotion(motionKey); const r = R72[motionKey]; const appear = now || !r || r[1] === 'appear';
  return <Fx on={on && !!r} kind={r ? r[0] : 'rise'} trigger={trigger} changesOnly={!appear} loop={false} style={style}>{children}</Fx>;
}
