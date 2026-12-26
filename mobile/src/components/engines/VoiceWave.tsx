// Voice bubble (features.voiceLooks, OFF): the sound of a voice note as bars, a wave or dots. Drag along it to jump.
import React, { useMemo, useRef, useState } from 'react';
import { PanResponder, View } from 'react-native';
import Svg, { Path } from 'react-native-svg';
import { t as $t } from '../../lib/config';
import { STEPS, wavePath } from '../../lib/voiceWave';
const H = 44; const FLAT = Array(STEPS).fill(0.3);
export function VoiceWave({ levels, at, look, color, dim, onJump }: { levels: number[] | null; /** 0 to 1 */ at: number; look: string; color: string; dim: string; /** let go here */ onJump: (at: number) => void }) {
  const a = levels ?? FLAT; const [w, setW] = useState(0); const [hold, setHold] = useState<number | null>(null); const p = hold ?? at; const now = useRef({ w, onJump, at: 0, x0: 0 }); Object.assign(now.current, { w, onJump });
  const put = (x: number) => { const n = now.current; if (!n.w) return; n.at = Math.min(1, Math.max(0, x / n.w)); setHold(n.at); };
  const pan = useRef(PanResponder.create({ onStartShouldSetPanResponder: () => true, onMoveShouldSetPanResponderCapture: () => true, onPanResponderTerminationRequest: () => false,
    onPanResponderGrant: e => { now.current.x0 = e.nativeEvent.locationX; put(now.current.x0); }, onPanResponderMove: (_e, g) => put(now.current.x0 + g.dx), onPanResponderRelease: () => { now.current.onJump(now.current.at); setHold(null); }, onPanResponderTerminate: () => setHold(null) })).current;
  const d = useMemo(() => (look === 'Wave' && w ? wavePath(a, w, H) : ''), [look, w, a]); const said = `${Math.round(p * 100)}%`;
  return <View {...pan.panHandlers} onLayout={e => setW(e.nativeEvent.layout.width)} accessible accessibilityRole="adjustable" accessibilityLabel={$t('app.components.engines.VoiceWave.place', 'Place in the voice note')} accessibilityValue={{ min: 0, max: 100, now: Math.round(p * 100), text: said }}
    accessibilityActions={[{ name: 'increment' }, { name: 'decrement' }]} onAccessibilityAction={e => onJump(Math.min(1, Math.max(0, at + (e.nativeEvent.actionName === 'increment' ? 0.1 : -0.1))))} style={{ height: H, justifyContent: 'center', direction: 'ltr' }}>
    <View pointerEvents="none" style={{ height: H, flexDirection: 'row', alignItems: 'center', justifyContent: 'space-between' }}>
      {look === 'Wave' ? (d ? <><Svg width={w} height={H} style={{ position: 'absolute', left: 0 }}><Path d={d} fill={dim} /></Svg><View style={{ position: 'absolute', left: 0, width: w * p, height: H, overflow: 'hidden' }}><Svg width={w} height={H}><Path d={d} fill={color} /></Svg></View></> : null)
        : a.map((v, i) => { const on = i / STEPS < p, near = Math.abs(i / STEPS - p) < 0.03 && p > 0; return look === 'Dots' ? <View key={i} style={{ width: 1.6 + v * (near ? 6.4 : 4.4), height: 1.6 + v * (near ? 6.4 : 4.4), borderRadius: 5, backgroundColor: on ? color : dim }} /> : <View key={i} style={{ width: 2.4, height: Math.max(3, v * H * (near ? 1 : 0.8)), borderRadius: 1.2, backgroundColor: on ? color : dim }} />; })}
    </View>
    <View pointerEvents="none" style={{ position: 'absolute', left: Math.max(0, p * w - 5.5), width: 11, height: 11, borderRadius: 5.5, backgroundColor: '#FFE27A', borderWidth: 1, borderColor: 'rgba(0,0,0,.25)' }} />
  </View>;
}
