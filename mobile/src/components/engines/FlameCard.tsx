// Friend flame (features.flamePage, OFF): the days two friends wrote to each other in a row, as a flame that grows, burns low, freezes or goes out.
import React, { useEffect, useRef, useState } from 'react';
import { Pressable, Text, View } from 'react-native';
import { LinearGradient } from 'expo-linear-gradient';
import Svg, { Circle, Ellipse, Path, Rect } from 'react-native-svg';
import { useSession } from '../../lib/api';
import { t as $t } from '../../lib/config';
import { chance } from '../../lib/crumbs';
import { flameSize, flameState, hoursLeft, tongue } from '../../lib/flame';
import { useEngineRun } from '../../lib/engineRun';
import { useScreenFocused } from '../../lib/oneSound';
import { S, T, vfs, vsp } from '../../theme/tokens';
import { Avatar } from '../UI';
import { HEART } from './Floaters';
const K = 'app.components.engines.FlameCard.';
export type FlameFacts = { current: number; todayDone: boolean; iSentToday?: boolean; frozen?: boolean; endsAt?: number; freeze?: { day: string | null; keeps: number; left: number; most: number }; with: { name?: string; hue?: number; avatar?: string | null } | null };
const SKY = { fed: ['#3A0D3F', '#FF6B3D'], lit: ['#3A0D3F', '#FF6B3D'], warm: ['#4A0D16', '#C02A2A'], ice: ['#0F3A5E', '#7FC8EA'], out: ['#2A2A35', '#55556A'] } as const;
export function FlameCard({ d, onWrite, onFreeze, busy }: { d: FlameFacts; onWrite: () => void; onFreeze: () => void; busy?: boolean }) {
  const { still, gap } = useEngineRun('flamePage'), here = useScreenFocused(); const me = useSession(s => s.accounts.find(a => a.id === s.activeId)); const [t, setT] = useState(0.6); const puff = useRef(0); const now = Date.now(); const state = flameState(d, now), hours = hoursLeft(d.endsAt, now), out = state === 'out', ice = state === 'ice';
  useEffect(() => { if (still || !here) return; const from = Date.now() - t * 1000; const x = setInterval(() => { puff.current *= 0.9; setT((Date.now() - from) / 1000); }, gap(50)); return () => clearInterval(x); }, [still, gap, here]);
  const s = flameSize(d.current) * (1 + puff.current * 0.25) * (state === 'warm' ? 0.72 + 0.1 * Math.sin(t * 12) : 1), C = ice ? ['#5AB8F0', '#A5E0FF', '#EEFAFF'] : ['#FF3D1F', '#FF9A1F', '#FFE36B'];
  const words = out ? $t(K + 'out', 'It went out') : ice ? $t(K + 'ice', 'Frozen, still safe') : state === 'fed' ? $t(K + 'fed', 'Done for today') : hours === null ? $t(K + 'lit', 'Burning') : hours < 4 ? $t(K + 'only', 'Only {n} h left').replace('{n}', String(Math.max(1, hours))) : $t(K + 'left', '{n} h left today').replace('{n}', String(hours));
  const f = d.freeze, can = !!f?.day && f.left > 0; const ink = out ? '#fff' : '#5A0F00'; const button = { minHeight: 44, borderRadius: 22, paddingHorizontal: vsp(22), alignItems: 'center', justifyContent: 'center' } as const;
  return <LinearGradient colors={[...SKY[state]]} style={{ borderRadius: 24, padding: S.lg, alignItems: 'center', gap: S.sm }}>
    <Pressable onPress={() => { puff.current = 1; }} accessible accessibilityRole="image" accessibilityLabel={`${$t(K + 'days_with', '{n} days in a row with {a}').replace('{n}', String(d.current)).replace('{a}', d.with?.name ?? '…')}. ${words}`}>
      <Svg width={220} height={200} viewBox="0 52 220 200">
        {out ? <>{[0, 1, 2, 3, 4, 5].map(i => { const a = (t * 0.3 + i / 6) % 1; return <Circle key={i} cx={110 + Math.sin(a * 9 + i) * 12} cy={214 - a * 130} r={8 + a * 16} fill="#C8C8D7" opacity={0.3 * (1 - a)} />; })}<Ellipse cx={110} cy={222} rx={40} ry={12} fill="#1B1B24" /></>
          : <>{[[1, 1], [0.72, 4], [0.42, 8]].map(([k, sp], i) => <React.Fragment key={i}><Path d={tongue(s * k, sp, t)} fill={C[i]} /><Ellipse cx={110} cy={226} rx={60.5 * s * k} ry={21 * s * k} fill={C[i]} /></React.Fragment>)}
            {ice ? <Rect x={34} y={60} width={152} height={186} rx={18} fill="rgba(220,245,255,.22)" stroke="rgba(255,255,255,.7)" strokeWidth={2} /> : [0, 1, 2, 3, 4, 5, 6, 7].map(i => { const a = (t * (0.5 + chance(i, 2) * 0.4) + chance(i, 1)) % 1; return <Circle key={i} cx={85 + chance(i, 5) * 50 + Math.sin(a * 6 + i) * 6} cy={210 - a * 150} r={1 + chance(i, 7) * 2} fill="#FFD96B" opacity={1 - a} />; })}</>}
      </Svg>
      <View pointerEvents="none" style={{ position: 'absolute', left: 0, right: 0, bottom: 14, alignItems: 'center' }}><Text style={{ color: ink, fontWeight: '900', fontSize: vfs(40), lineHeight: 46 }}>{d.current}</Text><Text style={{ color: ink, fontWeight: '800', fontSize: vfs(13) }}>{d.current === 1 ? $t(K + 'day', 'day') : $t(K + 'days', 'days')}</Text></View>
    </Pressable>
    <View style={{ flexDirection: 'row', alignItems: 'center', gap: 10 }}><Avatar name={me?.name ?? me?.handle ?? '?'} hue={me?.hue ?? 260} size={44} /><View style={{ width: 30, height: 4, borderRadius: 2, backgroundColor: 'rgba(255,255,255,.5)' }} /><Svg width={26} height={26} viewBox="0 0 24 24"><Path d={HEART} fill="#fff" /></Svg><View style={{ width: 30, height: 4, borderRadius: 2, backgroundColor: 'rgba(255,255,255,.5)' }} /><Avatar name={d.with?.name ?? '?'} hue={d.with?.hue ?? 20} uri={d.with?.avatar ?? undefined} size={44} /></View>
    <Text style={[T.h3, { color: '#fff' }]}>{words}</Text>
    {!d.todayDone && d.iSentToday && !out ? <Text style={{ color: '#fff' }}>{$t(K + 'waiting', 'You wrote today. Now it is their turn.')}</Text> : null}
    {can ? <Pressable accessibilityRole="button" disabled={busy} onPress={onFreeze} style={[button, { backgroundColor: '#DDF3FF', opacity: busy ? 0.6 : 1 }]}><Text style={{ color: '#0F3A5E', fontWeight: '800', textAlign: 'center' }}>{$t(K + 'use', 'Use a freeze pass and keep {n} days').replace('{n}', String(f!.keeps))}</Text></Pressable> : null}
    {f && (can || f.day) ? <Text style={{ color: '#fff', textAlign: 'center' }}>{f.left > 0 ? $t(K + 'passes', '{a} of {b} passes left this month').replace('{a}', String(f.left)).replace('{b}', String(f.most)) : $t(K + 'none', 'No freeze pass left this month')}</Text> : null}
    {d.todayDone ? null : <Pressable accessibilityRole="button" onPress={onWrite} style={[button, { backgroundColor: '#fff' }]}><Text style={{ color: '#5A0F00', fontWeight: '800' }}>{out ? $t(K + 'again', 'Light it again') : $t(K + 'write', 'Write to {a}').replace('{a}', d.with?.name?.split(' ')[0] ?? '…')}</Text></Pressable>}
  </LinearGradient>;
}
