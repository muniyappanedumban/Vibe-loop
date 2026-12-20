import { vfs } from '../theme/tokens';
import { Ev } from '../lib/motionEvent';
// vlq #378 trim slider: drag the two handles to pick the part of the video to keep. The window can't exceed `maxLen`
// (the admin limit for Short or Full video) or go under `minLen`. No extra native module: PanResponder + layout width.
import { t as $t } from '../lib/config';
import React, { useRef, useState } from 'react';
import { View, Text, PanResponder } from 'react-native';
import { C } from '../theme/tokens';

export function TrimBar({ duration, start, end, maxLen, minLen = 1, onChange }: { duration: number; start: number; end: number; maxLen: number; minLen?: number; onChange: (s: number, e: number) => void }) {
  const [w, setW] = useState(1); const ref = useRef({ start, end, w: 1 }); ref.current = { start, end, w };
  const toSec = (dx: number) => (dx / Math.max(1, ref.current.w)) * duration;
  const pan = (which: 'start' | 'end') => {
    let s0 = 0, e0 = 0;
    return PanResponder.create({
      onStartShouldSetPanResponder: () => true, onMoveShouldSetPanResponder: () => true,
      onPanResponderGrant: () => { s0 = ref.current.start; e0 = ref.current.end; },
      onPanResponderMove: (_e, g) => {
        const d = toSec(g.dx); let s = s0, e = e0;
        if (which === 'start') { s = Math.min(Math.max(0, s0 + d), e0 - minLen); if (e - s > maxLen) e = s + maxLen; }
        else { e = Math.max(Math.min(duration, e0 + d), s0 + minLen); if (e - s > maxLen) s = e - maxLen; }
        onChange(Math.round(Math.max(0, s) * 10) / 10, Math.round(Math.min(duration, e) * 10) / 10);
      },
    });
  };
  const ps = useRef(pan('start')).current, pe = useRef(pan('end')).current;
  const x = (t: number) => (t / Math.max(0.1, duration)) * w; const len = end - start; const over = len > maxLen + 0.05;
  return <Ev motionKey="glow.trim_handles" kind="rise"><View style={{ marginTop: 10 }}>
    <View onLayout={e => setW(e.nativeEvent.layout.width)} style={{ height: 44, justifyContent: 'center' }} accessibilityLabel={`Trim from ${start.toFixed(1)} to ${end.toFixed(1)} seconds`}>
      <View style={{ height: 8, borderRadius: 4, backgroundColor: C.line }} />
      <View style={{ position: 'absolute', left: x(start), width: Math.max(4, x(end) - x(start)), height: 8, borderRadius: 4, backgroundColor: over ? C.danger : C.violet }} />
      {([['start', start, ps], ['end', end, pe]] as const).map(([k, t, p]) => <View key={k} {...p.panHandlers} hitSlop={{ top: 12, bottom: 12, left: 12, right: 12 }}
        accessibilityRole="adjustable" accessibilityLabel={k === 'start' ? 'Trim start' : 'Trim end'}
        style={{ position: 'absolute', left: x(t) - 12, width: 24, height: 36, borderRadius: 8, backgroundColor: '#fff', borderWidth: 3, borderColor: over ? C.danger : C.violet }} />)}
    </View>
    <Text style={{ fontSize: vfs(12), color: over ? C.danger : C.inkSoft, fontWeight: '600' }}>{start.toFixed(1)}s → {end.toFixed(1)}s · {len.toFixed(1)}{$t("app.components.TrimBar.s_of", "s of")} {maxLen}{$t("app.components.TrimBar.s_max", "s max")}</Text>
  </View></Ev>;
}
