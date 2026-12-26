// Speed curve (speedCurve, OFF; owner 26 Dec 2026): the best second slow, the rest faster. Drag the dip on the line; the dot runs along it as fast as the video will.
import React, { useEffect, useRef, useState } from 'react';
import { PanResponder, Text, View } from 'react-native';
import Svg, { Circle, Line, Path } from 'react-native-svg';
import { t as $t } from '../../lib/config';
import { useEngineRun } from '../../lib/engineRun';
import { useEngineValues } from '../../lib/socialEngines';
import { curveLength, curvePath, curveSpeed, type Curve } from '../../lib/speedCurve';
import { S, T, vfs } from '../../theme/tokens';
import { Btn } from '../UI';
import { SlideBar } from '../SlideBar';
const K = 'app.components.engines.SpeedLine.'; const H = 120;
export function SpeedLine({ busy, onApply }: { busy: boolean; onApply: (c: Curve) => void }) {
  const own = useEngineValues('speedCurve'); const [c, setC] = useState<Curve>({ slow: own.curveSlow, fast: own.curveFast, at: 50, w: own.curveWide }); const [w, setW] = useState(0); const [u, setU] = useState(0); const { still, gap } = useEngineRun('speedCurve');
  const now = useRef({ c, w }); now.current = { c, w };
  useEffect(() => { if (still) return; let p = 0, last = Date.now(); const h = setInterval(() => { const n = Date.now(); p += ((n - last) / 1000) * curveSpeed(now.current.c, p) / 3; last = n; if (p > 1) p = 0; setU(p); }, gap(50)); return () => clearInterval(h); }, [still, gap]);
  const put = (x: number) => { const { w } = now.current; if (w) setC(q => ({ ...q, at: Math.max(15, Math.min(85, Math.round((x / w) * 100))) })); }; const from = useRef(0);
  const pan = useRef(PanResponder.create({ onStartShouldSetPanResponder: () => true, onMoveShouldSetPanResponder: () => true, onPanResponderTerminationRequest: () => false, onPanResponderGrant: e => { from.current = e.nativeEvent.locationX; put(from.current); }, onPanResponderMove: (_e, g) => put(from.current + g.dx) })).current;
  const Y = (v: number) => H - (v / 4) * H; const v = curveSpeed(c, u); const longer = curveLength(c, 10) / 10;
  return <View>
    <Text style={T.small}>{$t(K + 'how', 'Drag the dip to the moment that should be slow.')}</Text>
    <View {...pan.panHandlers} onLayout={e => setW(e.nativeEvent.layout.width)} accessible accessibilityRole="adjustable" accessibilityLabel={$t(K + 'place', 'Slow part at')} accessibilityValue={{ min: 15, max: 85, now: c.at, text: `${c.at}%` }} accessibilityActions={[{ name: 'increment' }, { name: 'decrement' }]}
      onAccessibilityAction={e => setC(q => ({ ...q, at: Math.max(15, Math.min(85, q.at + (e.nativeEvent.actionName === 'increment' ? 5 : -5))) }))} style={{ height: H, borderRadius: 14, backgroundColor: '#0e0a18', overflow: 'hidden', marginVertical: S.sm, direction: 'ltr' }}>
      {w ? <Svg pointerEvents="none" width={w} height={H}>{[1, 2, 3].map(n => <Line key={n} x1={0} x2={w} y1={Y(n)} y2={Y(n)} stroke="rgba(255,255,255,.18)" strokeWidth={1} />)}
        <Path d={`${curvePath(c, w, H)}L${w} ${H}L0 ${H}Z`} fill="rgba(255,224,74,.18)" /><Path d={curvePath(c, w, H)} stroke="#ffe04a" strokeWidth={3} fill="none" />
        {still ? null : <><Line x1={u * w} x2={u * w} y1={0} y2={H} stroke="rgba(255,255,255,.7)" strokeWidth={1.5} /><Circle cx={u * w} cy={Y(v)} r={6} fill="#fff" /></>}
        <Circle cx={(c.at / 100) * w} cy={Y(c.slow / 100)} r={10} fill="#ff3d6e" /></Svg> : null}
      {still ? null : <Text pointerEvents="none" importantForAccessibility="no" style={{ position: 'absolute', left: 10, top: 6, color: '#ffe04a', fontWeight: '800', fontSize: vfs(15) }}>{v.toFixed(v < 1 ? 2 : 1)}×</Text>}
    </View>
    <SlideBar label={$t(K + 'slow', 'Slowest')} value={c.slow} min={5} max={100} onChange={slow => setC(q => ({ ...q, slow }))} />
    <SlideBar label={$t(K + 'fast', 'Fastest')} value={c.fast} min={100} max={400} step={10} onChange={fast => setC(q => ({ ...q, fast }))} />
    <SlideBar label={$t(K + 'long', 'Length')} value={c.w} min={5} max={40} step={1} onChange={x => setC(q => ({ ...q, w: x }))} />
    <Text style={[T.small, { marginTop: 4 }]}>{(longer >= 1 ? $t(K + 'longer', 'Your video gets {n}% longer.') : $t(K + 'shorter', 'Your video gets {n}% shorter.')).replace('{n}', String(Math.round(Math.abs(longer - 1) * 100)))}</Text>
    <Btn title={$t(K + 'apply', 'Use this curve')} disabled={busy} style={{ marginTop: S.md }} onPress={() => onApply(c)} />
  </View>;
}
