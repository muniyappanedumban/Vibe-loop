// Simple version, touch first (owner, 13 Dec, H3). SwipeRow: pull a row sideways for its buttons. SwipeToReply: pull a message to answer it.
// Built-in PanResponder, like SwipeReveal (one action, Ring Log); no package. Every action here is also in the hold menu and is
// announced to screen readers as an action, so nobody has to know the gesture. Reduce Motion: no spring, the row just moves.
import { along, isRtl } from '../lib/rtl';
import { vfs } from '../theme/tokens';
import React, { useEffect, useMemo, useRef, useState } from 'react';
import { Animated, PanResponder, Pressable, Text, View } from 'react-native';
import { reduceMotion } from '../lib/motion';
import { Ev } from '../lib/motionEvent';
import { buzz } from '../lib/comfort';
import { ACTION_W, REPLY_AT, clampX, pullX, restAt, sideways } from '../lib/swipeRules';

let pulledAt = 0;
/** The finger has just let go of a pulled row: in a browser that also sends a tap, which must not open the chat. */
export const justSwiped = () => Date.now() - pulledAt < 350;
/** One open row at a time: starting to pull a row closes the one that was open. */
let shutOpen: (() => void) | null = null;
export type SwipeAction = { key: string; label: string; icon: React.ReactNode; color: string; ink: string; onPress: () => void };

export function SwipeRow({ left = [], right = [], children }: { left?: SwipeAction[]; right?: SwipeAction[]; children: React.ReactNode }) {
  const x = useRef(new Animated.Value(0)).current; const at = useRef(0); const [open, setOpen] = useState(false); const n = useRef([0, 0]); n.current = [left.length, right.length];
  const to = (v: number) => { at.current = v; setOpen(v !== 0); if (reduceMotion()) x.setValue(v); else Animated.spring(x, { toValue: v, useNativeDriver: true, bounciness: 2, speed: 18 }).start(); };
  const shut = useRef(() => {}); shut.current = () => to(0); const mine = useRef(() => shut.current()).current;
  useEffect(() => () => { if (shutOpen === mine) shutOpen = null; }, [mine]);
  const pan = useMemo(() => PanResponder.create({
    onMoveShouldSetPanResponder: (e, g) => e.nativeEvent.touches.length <= 1 && sideways(g.dx, g.dy),
    onPanResponderGrant: () => { if (shutOpen && shutOpen !== mine) shutOpen(); shutOpen = mine; },
    onPanResponderTerminationRequest: () => false,      // once sideways, the list doesn't take the finger back
    onPanResponderMove: (_, g) => x.setValue(clampX(at.current + along(g.dx), n.current[0], n.current[1])),
    onPanResponderRelease: (_, g) => { pulledAt = Date.now(); to(restAt(at.current + along(g.dx), n.current[0], n.current[1])); },
    onPanResponderTerminate: () => to(0),
  }), []);      // eslint-disable-line react-hooks/exhaustive-deps
  const side = (list: SwipeAction[], s: 'left' | 'right') => list.length ? (
    <Animated.View style={{ position: 'absolute', top: 0, bottom: 0, [s]: 0, flexDirection: 'row', opacity: x.interpolate({ inputRange: [-8, 0, 8], outputRange: s === 'left' ? [0, 0, 1] : [1, 0, 0], extrapolate: 'clamp' }) }} accessibilityElementsHidden importantForAccessibility="no-hide-descendants">
      {list.map(a => <Pressable accessibilityRole="button" key={a.key} onPress={() => { to(0); a.onPress(); }} style={{ width: ACTION_W, backgroundColor: a.color, alignItems: 'center', justifyContent: 'center', gap: 4 }}>
        <Ev motionKey="hush.swipe_actions" kind="pop" when={open} trigger={open}>{a.icon}</Ev><Text numberOfLines={1} adjustsFontSizeToFit style={{ color: a.ink, fontSize: vfs(12), fontWeight: '700' }}>{a.label}</Text></Pressable>)}
    </Animated.View>) : null;   // drawn only while pulled, so nothing shows through a glass row
  return (
    <View style={{ overflow: 'hidden' }}>
      {side(left, 'left')}{side(right, 'right')}
      <Animated.View {...pan.panHandlers} style={{ transform: [{ translateX: isRtl() ? Animated.multiply(x, -1) : x }] }}>{children}</Animated.View>
    </View>
  );
}

export function SwipeToReply({ on, onReply, icon, children }: { on: boolean; onReply: () => void; icon: React.ReactNode; children: React.ReactNode }) {
  const x = useRef(new Animated.Value(0)).current; const far = useRef(false); const now = useRef({ on, onReply }); now.current = { on, onReply };
  const back = () => { far.current = false; if (reduceMotion()) x.setValue(0); else Animated.spring(x, { toValue: 0, useNativeDriver: true, bounciness: 0, speed: 24 }).start(); };
  const pan = useMemo(() => PanResponder.create({
    onMoveShouldSetPanResponder: (e, g) => now.current.on && e.nativeEvent.touches.length <= 1 && along(g.dx) > 0 && sideways(g.dx, g.dy),
    onPanResponderTerminationRequest: () => false,
    onPanResponderMove: (_, g) => { const v = pullX(along(g.dx)); x.setValue(v); if (v >= REPLY_AT !== far.current) { far.current = v >= REPLY_AT; if (far.current) buzz(); } },
    onPanResponderRelease: (_, g) => { const go = pullX(along(g.dx)) >= REPLY_AT; back(); if (go) now.current.onReply(); },
    onPanResponderTerminate: back,
  }), []);      // eslint-disable-line react-hooks/exhaustive-deps
  if (!on) return <>{children}</>;
  return (
    <View>
      <Animated.View pointerEvents="none" accessibilityElementsHidden importantForAccessibility="no-hide-descendants"
        style={{ position: 'absolute', left: 4, top: 0, bottom: 0, justifyContent: 'center', opacity: x.interpolate({ inputRange: [0, 20, REPLY_AT], outputRange: [0, 0.3, 1] }) }}>{icon}</Animated.View>
      <Animated.View {...pan.panHandlers} style={{ transform: [{ translateX: isRtl() ? Animated.multiply(x, -1) : x }] }}>{children}</Animated.View>
    </View>
  );
}
