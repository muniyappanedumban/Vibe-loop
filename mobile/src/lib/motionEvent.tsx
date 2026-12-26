// One motion for one real event. Without `trigger` it plays when the thing appears; with it, only when the value changes while `when` is true.
import React from 'react';
import { Animated, StyleProp, ViewStyle } from 'react-native';
import { Fx, FxKind, useMotion } from './motion';
import { EffectPlay, useEffectFor } from './effectsKit';
type P = { motionKey: string; kind: Exclude<FxKind, 'sway' | 'float' | 'nudge'>; when?: boolean; trigger?: unknown; children: React.ReactNode; style?: StyleProp<ViewStyle> };
export function Ev(p: P) {
  const play = useEffectFor(p.motionKey);      // effects engine (owner yes 26 Dec): the admin's effect for this place, else today's movement
  return play ? <EffectPlay play={play} active={p.when !== false} changesOnly={'trigger' in p} trigger={p.trigger} style={p.style}>{p.children}</EffectPlay> : <EvToday {...p} />;
}
function EvToday(p: P) {
  const on = useMotion(p.motionKey);
  return <Fx on={on && p.when !== false} kind={p.kind} changesOnly={'trigger' in p} trigger={p.trigger} style={p.style}>{p.children}</Fx>;
}

// Leaving: the one way a row fades out before it is removed (R72; vibeloop1, 4 Dec). The action runs AFTER the fade; if it fails, the row comes back.
// OFF (the key not allowed, or Reduce Motion, both through useMotion): the action runs at once, as if this weren't here.
import { leaveStep } from './leaveRule';
export { LEAVE_MS, leaveStep } from './leaveRule';
import { LEAVE_MS } from './leaveRule';
export function useLeave(motionKey: string) {
  const on = useMotion(motionKey); const [going, setGoing] = React.useState<ReadonlySet<string>>(new Set());
  const mark = (id: string, g: boolean) => setGoing(s => { const n = new Set(s); g ? n.add(id) : n.delete(id); return n; });
  return { going, leave: (id: string, act: () => unknown) => leaveStep(on, id, act, mark, (f, ms) => setTimeout(f, ms)) };
}
/** Wrap a row; `going` from useLeave().going.has(id). Fades and shrinks it while leaving; nothing at all otherwise. */
export function Leaving({ going, children, style }: { going: boolean; children: React.ReactNode; style?: StyleProp<ViewStyle> }) {
  const v = React.useRef(new Animated.Value(1)).current;
  React.useEffect(() => { Animated.timing(v, { toValue: going ? 0 : 1, duration: going ? LEAVE_MS : 0, useNativeDriver: true }).start(); }, [going]);
  return <Animated.View style={[style, { opacity: v, transform: [{ scaleY: v.interpolate({ inputRange: [0, 1], outputRange: [0.85, 1] }) }] }]} accessibilityElementsHidden={going} importantForAccessibility={going ? 'no-hide-descendants' : 'auto'}>{children}</Animated.View>;
}
