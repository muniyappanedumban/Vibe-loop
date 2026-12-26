// After a while of screen (day-rest-your-eyes, OFF): look at something far away for 20 seconds. A line fills by itself (not with Less motion), then it goes away by itself.
import React, { useEffect, useRef } from 'react';
import { Animated, Easing, View } from 'react-native';
import { t as $t } from '../../lib/config';
import { useReduceMotion } from '../../lib/motion';
import { useSkyline } from '../../theme/skylineHooks';
import { C, S } from '../../theme/tokens';
import { Strip } from './Strip';

const K = 'app.handy.live.', LOOK = 20_000;
export function RestEyes({ onDone }: { onDone: () => void }) {
  const v = useRef(new Animated.Value(0)).current, sky = useSkyline('glow'), still = useReduceMotion(); useEffect(() => { const h = setTimeout(onDone, LOOK + 400); return () => clearTimeout(h); }, []);
  useEffect(() => { if (still) return; const a = Animated.timing(v, { toValue: 1, duration: LOOK, easing: Easing.linear, useNativeDriver: false }); a.start(); return () => a.stop(); }, [still]);
  return <Strip id="day-rest-your-eyes" icon="eye" onClose={onDone} style={{ elevation: 6, shadowColor: '#000', shadowOpacity: 0.15, shadowRadius: 8, shadowOffset: { width: 0, height: 2 } }} big={$t(K + 'rest', 'Rest your eyes')} sub={$t(K + 'rest_words', 'Look at something far away for 20 seconds. This goes away by itself.')}>
    {still ? null : <View accessibilityElementsHidden importantForAccessibility="no-hide-descendants" style={{ height: 6, borderRadius: 3, overflow: 'hidden', backgroundColor: sky?.c.line ?? C.track, marginBottom: S.xs }}><Animated.View style={{ height: 6, borderRadius: 3, backgroundColor: sky?.c.accent ?? C.violet, width: v.interpolate({ inputRange: [0, 1], outputRange: ['0%', '100%'] }) }} /></View>}</Strip>;
}
