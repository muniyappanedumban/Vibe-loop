// Sign-in hero, cinematic (features.signinCinema, OFF until the owner turns it on in admin).
// Drifting light orbs, twinkling sparks and a slow light sweep behind the title; the moji row bobs in turn;
// Sign in and Create account sit inside the hero with a sliding highlight, hover lift and press squeeze.
// Everything stands still when reduced motion, safe mode or the motion switches say so.
import { vfs, vsp } from '../theme/tokens';
import React, { useEffect, useRef, useState } from 'react';
import { liveSheet } from '../theme/liveSheet';
import { LinearGradient } from 'expo-linear-gradient';
import { VibeMoji } from './VibeMoji';
import { BubbleMoji } from '../chat/BubbleMojiView';
import { Animated, Platform, Pressable, StyleSheet, Text, View } from 'react-native';
import { reduceMotion } from '../lib/motion';
import { t as $t } from '../lib/config';
import { DUR, EASE } from '../theme/motionTokens';

const ND = Platform.OS !== 'web';
const loop = (v: Animated.Value, ms: number, delay = 0) => Animated.loop(Animated.sequence([
  Animated.delay(delay),
  Animated.timing(v, { toValue: 1, duration: ms, easing: EASE.wave, useNativeDriver: ND }),
  Animated.timing(v, { toValue: 0, duration: ms, easing: EASE.wave, useNativeDriver: ND }),
]));

function useLoop(ms: number, delay = 0) {
  const v = useRef(new Animated.Value(0)).current;
  useEffect(() => { if (reduceMotion()) return; const a = loop(v, ms, delay); a.start(); return () => a.stop(); }, [v, ms, delay]);
  return v;
}

/** The moving light behind the hero: three soft orbs, five sparks and a sweep. Never takes a touch. */
export function CinemaLayer({ hot }: { hot: boolean }) {
  const a = useLoop(DUR.ambient + DUR.breath), b = useLoop(DUR.ambient + DUR.ambient, DUR.gentle), c = useLoop(DUR.ambient + DUR.story, DUR.story), sweep = useRef(new Animated.Value(0)).current;
  const glow = useRef(new Animated.Value(0)).current;
  useEffect(() => {
    if (reduceMotion()) return;
    const s = Animated.loop(Animated.sequence([Animated.delay(DUR.breath), Animated.timing(sweep, { toValue: 1, duration: DUR.story, easing: EASE.out, useNativeDriver: ND })]));   // loop resets to 0 each round
    s.start(); return () => s.stop();
  }, [sweep]);
  useEffect(() => { if (reduceMotion()) { glow.setValue(0); return; } Animated.timing(glow, { toValue: hot ? 1 : 0, duration: DUR.quick, useNativeDriver: ND }).start(); }, [hot, glow]);
  const orb = (v: Animated.Value, dx: number, dy: number) => ({ transform: [{ translateX: v.interpolate({ inputRange: [0, 1], outputRange: [0, dx] }) }, { translateY: v.interpolate({ inputRange: [0, 1], outputRange: [0, dy] }) }, { scale: glow.interpolate({ inputRange: [0, 1], outputRange: [1, 1.18] }) }] });
  return <View pointerEvents="none" style={StyleSheet.absoluteFill}>
    <View style={[StyleSheet.absoluteFill, { overflow: 'hidden', borderRadius: 30 }]}>
      <Animated.View style={[st.orb, { width: 170, height: 170, top: -60, right: -40, backgroundColor: 'rgba(255,255,255,0.16)' }, orb(a, -26, 18)]} />
      <Animated.View style={[st.orb, { width: 120, height: 120, bottom: -50, left: -30, backgroundColor: 'rgba(160,220,255,0.18)' }, orb(b, 30, -14)]} />
      <Animated.View style={[st.orb, { width: 70, height: 70, top: 40, left: '55%', backgroundColor: 'rgba(255,200,240,0.16)' }, orb(c, -18, 22)]} />
      {[[18, 30], [64, 10], [86, 36], [78, 8], [48, 22]].map(([x, y], i) => <Spark key={i} x={x} y={y} delay={i * DUR.emphasis} />)}
      <Animated.View style={[st.sweep, { transform: [{ translateX: sweep.interpolate({ inputRange: [0, 1], outputRange: [-220, 520] }) }, { rotate: '18deg' }] }]} />
    </View>
  </View>;
}

function Spark({ x, y, delay }: { x: number; y: number; delay: number }) {
  const v = useLoop(DUR.longer, delay);
  return <Animated.View style={[st.spark, { left: `${x}%`, top: `${y}%`, opacity: reduceMotion() ? 0.5 : v.interpolate({ inputRange: [0, 1], outputRange: [0.15, 0.95] }), transform: [{ scale: v.interpolate({ inputRange: [0, 1], outputRange: [0.6, 1.25] }) }] }]} />;
}

/** One moji that bobs and tilts on its own beat, and hops a little when the hero is hovered. */
export function CinemaBob({ i, hot, children }: { i: number; hot: boolean; children: React.ReactNode }) {
  const v = useLoop(DUR.story + i * DUR.flick, i * DUR.quick), h = useRef(new Animated.Value(0)).current;
  useEffect(() => { if (reduceMotion()) { h.setValue(0); return; } Animated.spring(h, { toValue: hot ? 1 : 0, friction: 5, useNativeDriver: ND }).start(); }, [hot, h]);
  return <Animated.View style={{ transform: [
    { translateY: Animated.add(v.interpolate({ inputRange: [0, 1], outputRange: [0, -6] }), h.interpolate({ inputRange: [0, 1], outputRange: [0, -4 - i * 2] })) },
    { rotate: v.interpolate({ inputRange: [0, 1], outputRange: [i % 2 ? '-5deg' : '5deg', i % 2 ? '4deg' : '-4deg'] }) },
  ] }}>{children}</Animated.View>;
}

/** Sign in / Create account inside the hero: a white pill slides under the chosen one; hover lifts, press squeezes. */
export function CinemaTabs({ tab, signupOpen, onTab }: { tab: 'in' | 'up'; signupOpen: boolean; onTab: (t: 'in' | 'up') => void }) {
  const [w, setW] = useState(0); const x = useRef(new Animated.Value(tab === 'up' ? 1 : 0)).current;
  useEffect(() => { const at = tab === 'up' ? 1 : 0; if (reduceMotion()) { x.setValue(at); return; } Animated.spring(x, { toValue: at, friction: 7, tension: 70, useNativeDriver: ND }).start(); }, [tab, x]);      // Less motion: the pill is there at once
  const items = signupOpen ? (['in', 'up'] as const) : (['in'] as const);
  return <View style={st.tabs} onLayout={e => setW(e.nativeEvent.layout.width)} accessibilityRole="tablist">
    {w ? <Animated.View pointerEvents="none" style={[st.pill, { width: (w - 8) / items.length, transform: [{ translateX: x.interpolate({ inputRange: [0, 1], outputRange: [0, (w - 8) / items.length] }) }] }]} /> : null}
    {items.map(m => <TabBtn key={m} on={tab === m} label={m === 'in' ? $t('app.screens.SignIn.sign_in', 'Sign in') : $t('app.screens.SignIn.create_account', 'Create account')} onPress={() => onTab(m)} />)}
  </View>;
}

function TabBtn({ on, label, onPress }: { on: boolean; label: string; onPress: () => void }) {
  const s = useRef(new Animated.Value(0)).current; const [hov, setHov] = useState(false);
  const to = (v: number) => { if (reduceMotion()) { s.setValue(0); return; } Animated.spring(s, { toValue: v, friction: 6, useNativeDriver: ND }).start(); };
  return <Pressable onPress={onPress} onHoverIn={() => { setHov(true); to(1); }} onHoverOut={() => { setHov(false); to(0); }} onPressIn={() => to(-1)} onPressOut={() => to(hov ? 1 : 0)}
    accessibilityRole="tab" accessibilityState={{ selected: on }} style={{ flex: 1 }}>
    <Animated.View style={[st.tab, { transform: [{ translateY: s.interpolate({ inputRange: [-1, 0, 1], outputRange: [1, 0, -2] }) }, { scale: s.interpolate({ inputRange: [-1, 0, 1], outputRange: [0.95, 1, 1.03] }) }] }]}>
      <Text numberOfLines={1} adjustsFontSizeToFit minimumFontScale={0.75} style={[st.tabT, { color: on ? '#1d1b4f' : '#fff', opacity: on || hov ? 1 : 0.85 }]}>{label}</Text>
    </Animated.View>
  </Pressable>;
}

/** The whole hero, for a screen that has none of its own (the Skyline sign-in): the same look as the classic one. */
export function CinemaHero({ colors, title, sub, tab, signupOpen, onTab }: { colors: string[]; title: string; sub: string; tab: 'in' | 'up'; signupOpen: boolean; onTab: (t: 'in' | 'up') => void }) {
  const [hot, setHot] = useState(false);
  return <Pressable accessible={false} onHoverIn={() => setHot(true)} onHoverOut={() => setHot(false)} style={{ cursor: 'auto' } as any}>
    <LinearGradient colors={colors as any} start={{ x: 0, y: 0 }} end={{ x: 1, y: 1 }} style={st.hero}>
      <CinemaLayer hot={hot} />
      <View style={{ flexDirection: 'row', gap: 4 }}>
        <CinemaBob i={0} hot={hot}><VibeMoji id={7} size={42} /></CinemaBob><CinemaBob i={1} hot={hot}><BubbleMoji id={17} size={42} /></CinemaBob>
        <CinemaBob i={2} hot={hot}><VibeMoji id={3} size={42} /></CinemaBob><CinemaBob i={3} hot={hot}><BubbleMoji id={88} size={42} /></CinemaBob>
      </View>
      <Text style={st.h} accessibilityRole="header">{title}</Text>
      <Text style={st.p}>{sub}</Text>
      <CinemaTabs tab={tab} signupOpen={signupOpen} onTab={onTab} />
    </LinearGradient>
  </Pressable>;
}

const st = liveSheet(() => StyleSheet.create({
  hero: { borderRadius: 30, padding: vsp(22), overflow: 'hidden' },
  h: { color: '#fff', fontSize: vfs(28), lineHeight: 36, fontWeight: '700', letterSpacing: -1, marginTop: 14 },
  p: { color: 'rgba(255,255,255,0.78)', fontWeight: '600', marginTop: 4 },
  orb: { position: 'absolute', borderRadius: 999 },
  spark: { position: 'absolute', width: 5, height: 5, borderRadius: 3, backgroundColor: '#fff' },
  sweep: { position: 'absolute', top: -60, bottom: -60, width: 70, backgroundColor: 'rgba(255,255,255,0.13)' },
  tabs: { flexDirection: 'row', marginTop: 18, padding: vsp(4), borderRadius: 999, backgroundColor: 'rgba(255,255,255,0.16)', borderWidth: 1, borderColor: 'rgba(255,255,255,0.28)' },
  pill: { position: 'absolute', top: 4, bottom: 4, left: 4, borderRadius: 999, backgroundColor: '#fff' },
  tab: { minHeight: 44, borderRadius: 999, alignItems: 'center', justifyContent: 'center', paddingHorizontal: vsp(4) },
  tabT: { fontWeight: '800', fontSize: vfs(14) },
}));
