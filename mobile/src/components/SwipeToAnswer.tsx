// R72 (vibeloop4): swipe the pill right to answer (features.callSwipeAnswer, OFF). Built-in PanResponder, no package. Released early, it
// snaps back. Screen readers get one button that answers (no drag needed), and so does a plain tap on the pill.
import { vsp } from '../theme/tokens';
import React, { useRef } from 'react';
import { Animated, PanResponder, Pressable, Text, View } from 'react-native';
import { useMotion } from '../lib/motion';
export const TRACK_W = 260, KNOB = 64;
/** Pure: a release past 70 % of the track answers. */
export const answers = (dx: number) => dx >= (TRACK_W - KNOB) * 0.7;
/** look: the colours of the track, the words and the knob; without it those of a call. */
export function SwipeToAnswer({ label, onAnswer, look }: { label: string; onAnswer: () => unknown; look?: { track: string; ink: string; knob: string } }) {
  const animate = useMotion('hush.r72_hush_calls_swipe_to_answer_track'); const x = useRef(new Animated.Value(0)).current; const done = useRef(false);
  const now = useRef(onAnswer); now.current = onAnswer;      // the slider is made once; a driver may change the price before sliding
  const back = () => animate ? Animated.spring(x, { toValue: 0, useNativeDriver: true, bounciness: 6 }).start() : x.setValue(0);
  const go = () => { if (done.current) return; done.current = true; Promise.resolve().then(() => now.current()).catch(() => {}).finally(() => setTimeout(() => { done.current = false; back(); }, 3000)); };   // a failed answer (no mic, ended elsewhere) can be tried again (vibeloop5 LOW 1)
  const pan = useRef(PanResponder.create({
    onStartShouldSetPanResponder: () => true,
    onPanResponderMove: (_, g) => x.setValue(Math.max(0, Math.min(TRACK_W - KNOB, g.dx))),
    onPanResponderRelease: (_, g) => { if (answers(g.dx)) { x.setValue(TRACK_W - KNOB); go(); } else if (Math.abs(g.dx) < 6) go(); else back(); },
    onPanResponderTerminate: back,
  })).current;
  return <View accessible accessibilityRole="button" accessibilityLabel={label} onAccessibilityTap={go} accessibilityActions={[{ name: 'activate', label }]} onAccessibilityAction={go}
    style={{ width: TRACK_W, height: KNOB + 8, borderRadius: (KNOB + 8) / 2, backgroundColor: look?.track ?? 'rgba(255,255,255,.18)', justifyContent: 'center', padding: vsp(4) }}>
    <Text style={{ position: 'absolute', alignSelf: 'center', color: look?.ink ?? '#fff', fontWeight: '700' }} importantForAccessibility="no">{label} ›</Text>
    <Animated.View {...pan.panHandlers} style={{ width: KNOB, height: KNOB, borderRadius: KNOB / 2, backgroundColor: look?.knob ?? '#1F5CFF', transform: [{ translateX: x }] }} />
  </View>;
}
