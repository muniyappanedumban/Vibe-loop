// One value on a bar: drag it, tap a place, or use the screen reader's up and down. Used by the looks and the social engines.
import React, { useRef, useState } from 'react';
import { PanResponder, Text, View } from 'react-native';
import { C, S, vfs } from '../theme/tokens';
export const onStep = (v: number, min: number, max: number, step: number) => { const n = Math.min(max, Math.max(min, min + Math.round((v - min) / step) * step)); return Math.round(n * 1000) / 1000; };
export function SlideBar({ label, value, min = 0, max = 100, step = 5, unit = '%', dark, color, onChange, onDone, shown }: { /** what a person reads instead of the bare number: 18:36 */ shown?: string; label: string; value: number; min?: number; max?: number; step?: number; unit?: string; dark?: boolean; color?: string;
  onChange: (v: number) => void; /** let go */ onDone?: (v: number) => void }) {
  const [w, setW] = useState(0); const now = useRef({ w: 0, x0: 0, v: value, onChange, onDone, min, max, step }); Object.assign(now.current, { w, v: value, onChange, onDone, min, max, step });
  const pan = useRef(PanResponder.create({
    onStartShouldSetPanResponder: () => true, onMoveShouldSetPanResponder: () => true, onPanResponderTerminationRequest: () => false,
    onPanResponderGrant: e => { now.current.x0 = e.nativeEvent.locationX; put(now.current.x0); }, onPanResponderMove: (_e, g) => put(now.current.x0 + g.dx), onPanResponderRelease: () => now.current.onDone?.(now.current.v),
  })).current;
  const put = (x: number) => { const n = now.current; if (!n.w) return; const v = onStep(n.min + (Math.min(n.w, Math.max(0, x)) / n.w) * (n.max - n.min), n.min, n.max, n.step); if (v !== n.v) { n.v = v; n.onChange(v); } };
  const ink = dark ? '#fff' : C.ink; const k = (Math.min(max, Math.max(min, value)) - min) / (max - min || 1);
  const by = (d: number) => { const v = onStep(value + d * step, min, max, step); onChange(v); onDone?.(v); };
  return <View style={{ flexDirection: 'row', alignItems: 'center', gap: S.sm }}>
    <Text style={{ color: ink, fontSize: vfs(12), fontWeight: '700', minWidth: 64 }} numberOfLines={2}>{label}</Text>
    <View {...pan.panHandlers} onLayout={e => setW(e.nativeEvent.layout.width)} accessible accessibilityRole="adjustable" accessibilityLabel={label} accessibilityValue={{ min, max, now: value, text: shown ?? `${value}${unit}` }}
      accessibilityActions={[{ name: 'increment' }, { name: 'decrement' }]} onAccessibilityAction={e => by(e.nativeEvent.actionName === 'increment' ? 1 : -1)} style={{ flex: 1, height: 44, justifyContent: 'center', direction: 'ltr' }}>
      <View pointerEvents="none" style={{ height: 4, borderRadius: 2, backgroundColor: dark ? 'rgba(255,255,255,.35)' : C.line }}><View style={{ width: `${k * 100}%`, height: 4, borderRadius: 2, backgroundColor: color ?? (dark ? '#fff' : C.violet) }} /></View>
      <View pointerEvents="none" style={{ position: 'absolute', left: Math.max(0, k * w - 11), width: 22, height: 22, borderRadius: 11, backgroundColor: '#fff', borderWidth: 1, borderColor: 'rgba(0,0,0,.18)', elevation: 2 }} />
    </View>
    <Text style={{ color: ink, fontSize: vfs(12), fontWeight: '700', minWidth: 42, textAlign: 'right' }}>{shown ?? `${value}${unit}`}</Text>
  </View>;
}
