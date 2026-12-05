// A moving theme over a photo or Blink (filters part 5, features.lookRecipes), drawn live with shapes of our own. One native-driven value moves all
// pieces. It never takes a touch. Reduce Motion, or a card that isn't playing: one still frame. It stops by itself after PLAY_MS.
import React, { useEffect, useRef, useState } from 'react';
import { Animated, AppState, Easing, StyleSheet, View } from 'react-native';
import { useStillFor } from '../lib/motion';
import { pieces, type ThemeKey } from '../lib/layers';
import { CanvasArt } from './CanvasArt';

export const FALL_MS = 7000, PLAY_MS = 21_000;
const CONFETTI = ['#FFD24A', '#E4572E', '#1FA2A6', '#EE7FA8', '#2FB67C'];
function Piece({ t, n, size }: { t: ThemeKey; n: number; size: number }) {
  if (t === 'petals') return <CanvasArt art="marigold" size={22 * size} />;
  if (t === 'diyas') return <CanvasArt art="diya" size={44} />;
  if (t === 'stars') return <CanvasArt art="star" size={16 * size} />;
  if (t === 'rain') return <View style={{ width: 2, height: 22 * size, borderRadius: 1, backgroundColor: 'rgba(200,225,255,.75)' }} />;
  if (t === 'confetti') return <View style={{ width: 8 * size, height: 13 * size, borderRadius: 2, backgroundColor: CONFETTI[n % CONFETTI.length], transform: [{ rotate: `${(n * 47) % 180}deg` }] }} />;
  return <View style={{ width: 2, height: 2, backgroundColor: n % 2 ? 'rgba(255,255,255,.35)' : 'rgba(0,0,0,.35)' }} />;
}
export function Theme({ theme, play = true }: { theme: ThemeKey; play?: boolean }) {
  const rm = useStillFor('both.festival_theme_fall'); const [box, setBox] = useState({ w: 0, h: 0 }); const v = useRef(new Animated.Value(0)).current;
  const [fg, setFg] = useState(AppState.currentState !== 'background'); useEffect(() => { const s = AppState.addEventListener('change', x => setFg(x === 'active')); return () => s.remove(); }, []);
  const moves = play && fg && !rm;
  useEffect(() => {
    v.setValue(0); if (!moves) return;
    const a = Animated.loop(Animated.timing(v, { toValue: 1, duration: FALL_MS, easing: Easing.linear, useNativeDriver: true }), { iterations: PLAY_MS / FALL_MS }); a.start(); return () => a.stop();
  }, [moves, theme]);
  const falls = theme !== 'diyas' && theme !== 'grain' && theme !== 'stars';
  return (
    <View pointerEvents="none" accessibilityElementsHidden importantForAccessibility="no-hide-descendants" style={[StyleSheet.absoluteFill, { overflow: 'hidden' }]} onLayout={e => setBox({ w: e.nativeEvent.layout.width, h: e.nativeEvent.layout.height })}>
      {box.h ? pieces(theme).map(p => {
        const H = box.h + 60, y0 = p.at * H - 30;   // a full fall ends where it began: no jump between rounds
        const at = { position: 'absolute' as const, left: theme === 'diyas' ? p.x * box.w - 22 : p.x * box.w, top: theme === 'diyas' ? box.h - 56 : theme === 'grain' || theme === 'stars' ? p.at * box.h : 0 };
        const move = falls ? { transform: [{ translateY: v.interpolate({ inputRange: [0, 1 - p.at, Math.min(1, 1 - p.at + 0.0001), 1], outputRange: [y0, H - 30, -30, y0] }) }] }
          : theme === 'grain' ? { opacity: v.interpolate({ inputRange: [0, 0.5, 1], outputRange: p.n % 2 ? [0.4, 1, 0.4] : [1, 0.4, 1] }) } : { opacity: v.interpolate({ inputRange: [0, 0.25, 0.5, 0.75, 1], outputRange: p.n % 2 ? [1, 0.6, 1, 0.6, 1] : [0.7, 1, 0.7, 1, 0.7] }) };
        return <Animated.View key={p.n} style={[at, move]}><Piece t={theme} n={p.n} size={p.size} /></Animated.View>;
      }) : null}
    </View>
  );
}
