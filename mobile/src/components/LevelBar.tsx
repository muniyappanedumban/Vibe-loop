// A volume slider: drag, tap, or a screen reader's swipe up and down (steps of 10).
import React, { useMemo, useRef } from 'react';
import { PanResponder, Text, View } from 'react-native';
import { C, T } from '../theme/tokens';
import { levelAt } from '../lib/mixLevels';

export function LevelBar({ label, value, min = 0, onChange, disabled, text }: { /** what to show in place of the percent */ text?: string; label: string; value: number; min?: number; onChange: (v: number) => void; disabled?: boolean }) {
  const w = useRef(1), x0 = useRef(0); const L = useRef({ onChange, min, disabled }); L.current = { onChange, min, disabled };
  const pr = useMemo(() => {
    const to = (x: number) => { if (!L.current.disabled) L.current.onChange(levelAt(x, w.current, L.current.min)); };
    return PanResponder.create({ onStartShouldSetPanResponder: () => true, onMoveShouldSetPanResponder: () => true, onPanResponderTerminationRequest: () => false,
      onPanResponderGrant: e => { x0.current = e.nativeEvent.locationX; to(x0.current); }, onPanResponderMove: (_, s) => to(x0.current + s.dx) });
  }, []);
  return <View style={{ marginTop: 8, opacity: disabled ? 0.5 : 1 }}>
    <View style={{ flexDirection: 'row', justifyContent: 'space-between' }}><Text style={T.small}>{label}</Text><Text style={T.small}>{text ?? `${value}%`}</Text></View>
    <View {...pr.panHandlers} onLayout={e => { w.current = e.nativeEvent.layout.width; }} style={{ height: 44, justifyContent: 'center', direction: 'ltr' }} accessible accessibilityRole="adjustable" accessibilityLabel={label}
      accessibilityState={{ disabled: !!disabled }} accessibilityValue={{ min, max: 100, now: value, text: text ?? `${value}%` }} accessibilityActions={[{ name: 'increment' }, { name: 'decrement' }]}
      onAccessibilityAction={e => { if (!disabled) onChange(Math.max(min, Math.min(100, value + (e.nativeEvent.actionName === 'increment' ? 10 : -10)))); }}>
      <View pointerEvents="none" style={{ height: 8, borderRadius: 4, backgroundColor: C.line }}><View style={{ height: 8, borderRadius: 4, width: `${value}%`, backgroundColor: C.violet }} /></View>
      <View pointerEvents="none" style={{ position: 'absolute', left: `${value}%`, marginLeft: -11, width: 22, height: 22, borderRadius: 11, backgroundColor: '#fff', borderWidth: 3, borderColor: C.violet }} />
    </View>
  </View>;
}
