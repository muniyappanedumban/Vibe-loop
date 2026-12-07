// One motion for one real event. Without `trigger` it plays when the thing appears; with it, only when the value changes while `when` is true.
import React from 'react';
import { StyleProp, ViewStyle } from 'react-native';
import { Fx, FxKind, useMotion } from './motion';
type P = { motionKey: string; kind: Exclude<FxKind, 'sway' | 'float' | 'nudge'>; when?: boolean; trigger?: unknown; children: React.ReactNode; style?: StyleProp<ViewStyle> };
export function Ev(p: P) {
  const on = useMotion(p.motionKey);
  return <Fx on={on && p.when !== false} kind={p.kind} changesOnly={'trigger' in p} trigger={p.trigger} style={p.style}>{p.children}</Fx>;
}
