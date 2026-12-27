// One box of the 6-digit code, with its movement: the six come up one after the other, the next empty one has a blinking line, a digit pops in,
// and while the code is checked a small wave runs along them. Only the drawing moves: the real input lies over the boxes and takes keys from the first moment.
// Place both.sign_in_otp_boxes: the admin's switch, less motion and plain mode stop all of it.
import React, { useEffect, useRef } from 'react';
import { Animated, Easing, Platform, StyleProp, StyleSheet, ViewStyle } from 'react-native';
import { useMotion } from '../lib/motion';
import { DUR } from '../theme/motionTokens';
const ND = Platform.OS !== 'web';
export function CodeBox({ i, digit, here, busy, color, style, children }: { i: number; digit?: string; here: boolean; busy?: boolean; /** the line where the next digit goes */ color: string; style: StyleProp<ViewStyle>; children?: React.ReactNode }) {
  const mo = useMotion('both.sign_in_otp_boxes'), line = useMotion('both.signin_cursor');      // the line has its own place in the admin's list
  const inn = useRef(new Animated.Value(mo ? 0 : 1)).current, pop = useRef(new Animated.Value(1)).current, wave = useRef(new Animated.Value(0)).current, blink = useRef(new Animated.Value(1)).current;
  useEffect(() => { if (!mo) { inn.setValue(1); return; } const a = Animated.timing(inn, { toValue: 1, duration: DUR.quick, delay: i * 35, easing: Easing.out(Easing.cubic), useNativeDriver: ND }); a.start(); return () => a.stop(); }, [mo]);
  useEffect(() => { if (!mo || !digit) { pop.setValue(1); return; } pop.setValue(1.12); const a = Animated.spring(pop, { toValue: 1, speed: 30, bounciness: 10, useNativeDriver: ND }); a.start(); return () => a.stop(); }, [mo, digit]);
  useEffect(() => { if (!mo || !busy || !digit) { wave.setValue(0); return; }
    const a = Animated.loop(Animated.sequence([Animated.delay(i * 70), Animated.timing(wave, { toValue: -6, duration: DUR.micro, easing: Easing.out(Easing.quad), useNativeDriver: ND }), Animated.timing(wave, { toValue: 0, duration: DUR.micro, easing: Easing.in(Easing.quad), useNativeDriver: ND }), Animated.delay((5 - i) * 70 + 240)])); a.start(); return () => { a.stop(); wave.setValue(0); }; }, [mo, busy, !!digit]);
  useEffect(() => { if (!line || !here) { blink.setValue(1); return; }
    const a = Animated.loop(Animated.sequence([Animated.delay(420), Animated.timing(blink, { toValue: 0, duration: DUR.flick, useNativeDriver: ND }), Animated.delay(320), Animated.timing(blink, { toValue: 1, duration: DUR.flick, useNativeDriver: ND })])); a.start(); return () => a.stop(); }, [line, here]);
  const flat = StyleSheet.flatten(style) as ViewStyle; const own = Array.isArray(flat.transform) ? flat.transform : [];
  return <Animated.View style={[flat, { opacity: inn, transform: [...own, { translateY: inn.interpolate({ inputRange: [0, 1], outputRange: [14, 0] }) }, { translateY: wave }, { scale: pop }] as any }]}>
    {here && !digit ? <Animated.View style={{ position: 'absolute', width: 2, height: 24, borderRadius: 1, backgroundColor: color, opacity: blink }} /> : null}{children}
  </Animated.View>;
}
/** A code that was not right: the row shakes its head once. `wrong` is the reason on the page; the same words again shake again (they are cleared in between). */
export function CodeShake({ wrong, children }: { wrong?: string | null; children: React.ReactNode }) {
  const mo = useMotion('both.sign_in_otp_boxes'); const x = useRef(new Animated.Value(0)).current;
  useEffect(() => { if (!wrong || !mo) return; const to = (toValue: number) => Animated.timing(x, { toValue, duration: DUR.tick, useNativeDriver: ND }); const a = Animated.sequence([to(-9), to(8), to(-6), to(4), to(0)]); a.start(); return () => { a.stop(); x.setValue(0); }; }, [wrong, mo]);
  return <Animated.View style={{ transform: [{ translateX: x }] }}>{children}</Animated.View>;
}
