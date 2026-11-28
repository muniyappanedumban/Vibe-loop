// Motion plan 266 · Hush lanes (vibeloop5). One gated wrapper so every animated place names its exact catalogue key:
//   <Mo motionKey="hush.send_message" as="pop">…</Mo>
// useMotion(k) is false when the admin switched the place/area/master off or the phone has Reduce Motion on —
// then children render plain, with no animation. Built on the kit in lib/motion (no new dependency).
import React, { useEffect, useRef } from 'react';
import { Animated, Easing, StyleProp, ViewStyle } from 'react-native';
import { useMotion, FadeInUp, PopIn, Pulse } from '../lib/motion';

type Kind = 'rise' | 'pop' | 'pulse' | 'swing' | 'bounce' | 'spin' | 'fade' | 'shake' | 'slide' | 'sweep';
const ND = true;

function Once({ kind, children, style, loop }: { kind: 'swing' | 'bounce' | 'spin' | 'fade' | 'shake' | 'slide' | 'sweep'; children: React.ReactNode; style?: StyleProp<ViewStyle>; loop?: boolean }) {
  const v = useRef(new Animated.Value(0)).current;
  useEffect(() => {
    const t = Animated.timing(v, { toValue: 1, duration: kind === 'sweep' ? 1600 : kind === 'spin' ? 700 : kind === 'fade' ? 260 : 600, easing: kind === 'bounce' ? Easing.bounce : Easing.out(Easing.cubic), useNativeDriver: ND });
    const a = loop ? Animated.loop(Animated.sequence([t, Animated.timing(v, { toValue: 0, duration: 0, useNativeDriver: ND }), Animated.delay(900)])) : t;
    a.start(); return () => a.stop();
  }, []);
  const tr = kind === 'swing' ? [{ rotate: v.interpolate({ inputRange: [0, .25, .5, .75, 1], outputRange: ['0deg', '18deg', '-12deg', '6deg', '0deg'] }) }]
    : kind === 'shake' ? [{ translateX: v.interpolate({ inputRange: [0, .2, .4, .6, .8, 1], outputRange: [0, -6, 6, -4, 4, 0] }) }]
    : kind === 'bounce' ? [{ translateY: v.interpolate({ inputRange: [0, .5, 1], outputRange: [0, -6, 0] }) }]
    : kind === 'spin' ? [{ rotate: v.interpolate({ inputRange: [0, 1], outputRange: ['0deg', '360deg'] }) }]
    : kind === 'sweep' ? [{ translateY: v.interpolate({ inputRange: [0, 1], outputRange: [0, 250] }) }]
    : kind === 'slide' ? [{ translateX: v.interpolate({ inputRange: [0, 1], outputRange: [24, 0] }) }] : [];
  return <Animated.View style={[style, { opacity: kind === 'fade' || kind === 'slide' ? v : 1, transform: tr as any }]}>{children}</Animated.View>;
}

export function Mo({ motionKey: k, as, children, style, index = 0, on = true, loop }: { motionKey: string; as: Kind; children: React.ReactNode; style?: StyleProp<ViewStyle>; index?: number; on?: boolean; loop?: boolean }) {
  const ok = useMotion(k);
  // not allowed, or this instance shouldn't animate (e.g. an old message): plain render. Never pass on=false to PopIn (it parks at 0.6 scale).
  if (!ok || (!on && as !== 'pulse')) return style ? <Animated.View style={style}>{children}</Animated.View> : <>{children}</>;
  if (as === 'rise') return <FadeInUp index={index} style={style}>{children}</FadeInUp>;
  if (as === 'pop') return <PopIn style={style}>{children}</PopIn>;
  if (as === 'pulse') return <Pulse active={on} style={style}>{children}</Pulse>;
  return <Once kind={as} style={style} loop={loop}>{children}</Once>;
}
