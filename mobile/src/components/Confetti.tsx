// CAT10K M087.A03 confetti (vibeloop4): a short burst for real milestones (all flashcards done, an idea posted).
// Respects the person's "Confetti" setting and the system Reduce Motion setting; no package, plain Animated views.
import React, { useEffect, useRef } from 'react';
import { Animated, View, Dimensions, AccessibilityInfo } from 'react-native';
import { useA11yPrefs } from '../lib/a11yPrefs';
import { useCatalogOn, itemId } from '../lib/catalog10k';

const COLORS = ['#5B4BDB', '#E84393', '#F5A623', '#2BB3A3', '#C8F45A'];
export function Confetti({ fire }: { fire: number }) {
  const pref = useA11yPrefs(p => p.confetti); const allowed = useCatalogOn(itemId(87, 3, 1), 'glow'); const on = pref && allowed;   // both hooks always run
  const bits = useRef(Array.from({ length: 24 }, () => ({ y: new Animated.Value(0), x: Math.random(), r: Math.random() * 360, c: COLORS[Math.floor(Math.random() * COLORS.length)] }))).current;
  const [show, setShow] = React.useState(false);
  useEffect(() => {
    if (!fire || !on) return;
    AccessibilityInfo.isReduceMotionEnabled().then(rm => {
      if (rm) return; setShow(true);
      bits.forEach(b => b.y.setValue(0));
      Animated.stagger(15, bits.map(b => Animated.timing(b.y, { toValue: 1, duration: 1400, useNativeDriver: true }))).start(() => setShow(false));
    }).catch(() => {});
  }, [fire]);
  if (!show) return null;
  const { width, height } = Dimensions.get('window');
  return <View pointerEvents="none" accessibilityElementsHidden importantForAccessibility="no-hide-descendants" style={{ position: 'absolute', top: 0, left: 0, right: 0, bottom: 0 }}>
    {bits.map((b, i) => <Animated.View key={i} style={{ position: 'absolute', left: b.x * width, top: -20, width: 8, height: 14, borderRadius: 2, backgroundColor: b.c,
      transform: [{ translateY: b.y.interpolate({ inputRange: [0, 1], outputRange: [0, height * 0.8] }) }, { rotate: `${b.r}deg` }], opacity: b.y.interpolate({ inputRange: [0, 0.85, 1], outputRange: [1, 1, 0] }) }} />)}
  </View>;
}
