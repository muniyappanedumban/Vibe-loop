// The picture above the timing bar of the nine throw games. All drawn here in code: no picture file. The ground is drawn once per throw; only one or two small things move,
// as a transform, so an old phone keeps up. With Reduce Motion they stand at once where they land. It shows what happened and decides nothing (lib/games5/skill.ts does).
import React, { memo, useLayoutEffect, useMemo, useRef } from 'react';
import { Animated, Easing, Platform, View } from 'react-native';
import Svg, { Circle, Defs, Ellipse, G, Line, LinearGradient, Path, RadialGradient, Rect, Stop } from 'react-native-svg';
import { useArtId } from '../lib/artId';
import { useReduceMotion } from '../lib/motion';
import type { SkillId } from '../lib/games5/skill';
import { COINS, flight, HOP, MARBLES, POCKETS, REST, RINGS, STONES, VH, VW, type Key, type Shot } from '../lib/games5/skillScene';

const Lin = ({ id, a, b }: { id: string; a: string; b: string }) => <LinearGradient id={id} x1="0" y1="0" x2="0" y2="1"><Stop offset="0" stopColor={a} /><Stop offset="1" stopColor={b} /></LinearGradient>;
const Ball = ({ id, a, b, c }: { id: string; a: string; b: string; c: string }) => <RadialGradient id={id} cx="0.36" cy="0.3" r="0.75"><Stop offset="0" stopColor={a} /><Stop offset="0.45" stopColor={b} /><Stop offset="1" stopColor={c} /></RadialGradient>;
const Shade = ({ x, y, w = 8 }: { x: number; y: number; w?: number }) => <Ellipse cx={x} cy={y} rx={w} ry={w * 0.34} fill="#000" opacity={0.22} />;
const Stone = ({ x, y, f }: { x: number; y: number; f: string }) => <G transform={`translate(${x},${y})`}><Shade x={2} y={6} w={10} /><Path d="M-9,1 Q-8,-7 0,-7 Q9,-7 9,1 Q8,7 -1,7 Q-9,7 -9,1 Z" fill={`url(#${f})`} /></G>;
const Coin = ({ x, y, c, e }: { x: number; y: number; c: string; e: string }) => <G transform={`translate(${x},${y})`}><Ellipse cx={1.5} cy={3} rx={8.5} ry={8} fill="#000" opacity={0.25} /><Circle r={8} cy={1.4} fill={e} /><Circle r={8} fill={c} /><Circle r={5} fill="none" stroke={e} strokeWidth={1.2} /></G>;
const HUES = ['#2E7DD7', '#D7443E', '#2F9E62', '#E39A1B', '#7A4FD0', '#138C9A'];
const Marble = ({ x, y, i }: { x: number; y: number; i: number }) => <G transform={`translate(${x},${y})`}><Shade x={2} y={7} /><Circle r={8} fill={HUES[i % 6]} /><Path d="M-5,3 Q0,-5 6,-2" stroke="#fff" strokeOpacity={0.55} strokeWidth={2} fill="none" /><Circle cx={-3} cy={-3.4} r={2.2} fill="#fff" opacity={0.85} /></G>;
const coinInk = (id: SkillId, i: number): [string, string] => (id === 'carromtarget' ? ['#D8383F', '#8E1E26'] : i === 8 ? ['#D8383F', '#8E1E26'] : i % 2 ? ['#2B2A2E', '#0E0D10'] : ['#F3E2BE', '#B99A62']);

function Ground({ id, had, gone, g }: { id: SkillId; had: number; gone: number[]; g: string }) {
  const sky = <><Defs><Lin id={g + 's'} a="#7CC4F2" b="#E6F4FB" /><Lin id={g + 'g'} a="#A9C66A" b="#6E8F3E" /><Lin id={g + 'e'} a="#D9A871" b="#A8743F" /></Defs><Rect width={VW} height={VH} fill={`url(#${g}s)`} /></>;
  switch (id) {
    case 'gillidanda': return <>{sky}<Circle cx={270} cy={34} r={15} fill="#FFE08A" /><Path d="M0,120 Q70,92 150,116 T320,104 V190 H0 Z" fill="#8FB45B" /><Rect y={140} width={VW} height={50} fill={`url(#${g}e)`} />
      {[110, 160, 210, 260, 310].map(x => <Line key={x} x1={x} y1={148} x2={x + (x - 160) * 0.1} y2={190} stroke="#fff" strokeOpacity={0.45} strokeWidth={2} />)}
      <Shade x={46} y={164} w={20} /><Path d="M40,162 L43,132 L51,132 L55,162" stroke="#33415C" strokeWidth={6} fill="none" strokeLinejoin="round" /><Path d="M38,134 Q36,104 47,102 Q58,104 56,134 Z" fill="#E4572E" /><Circle cx={47} cy={92} r={9} fill="#8D5A3B" /><Path d="M38,91 Q38,80 48,81 Q58,83 56,91 Q48,85 38,91 Z" fill="#1F1A17" />
      <Path d="M53,110 L64,122" stroke="#8D5A3B" strokeWidth={5} strokeLinecap="round" /><Line x1={62} y1={120} x2={78} y2={150} stroke="#B07A3F" strokeWidth={5} strokeLinecap="round" /><Line x1={62} y1={119} x2={77} y2={148} stroke="#E0B071" strokeWidth={1.5} strokeLinecap="round" /></>;
    case 'lattu': return <><Defs><Lin id={g + 'lattug'} a="#C98B52" b="#8A5629" /><RadialGradient id={g + 'lattur'} cx="0.5" cy="0.4" r="0.6"><Stop offset="0" stopColor="#F0C48C" /><Stop offset="1" stopColor="#C98B52" /></RadialGradient></Defs>
      <Rect width={VW} height={VH} fill={`url(#${g}lattug)`} /><Ellipse cx={160} cy={142} rx={112} ry={42} fill="#000" opacity={0.18} /><Ellipse cx={160} cy={136} rx={112} ry={42} fill={`url(#${g}lattur)`} /><Ellipse cx={160} cy={136} rx={76} ry={27} fill="none" stroke="#fff" strokeOpacity={0.6} strokeWidth={2} strokeDasharray="6 5" />
      <Path d="M20,30 Q46,14 66,44" stroke="#F6E7C8" strokeWidth={3} fill="none" /><Path d="M-4,20 Q14,10 28,26 L22,42 Q6,44 -4,40 Z" fill="#8D5A3B" /></>;
    case 'paperplane': return <>{sky}<G fill="#fff" opacity={0.85}><Ellipse cx={70} cy={36} rx={26} ry={9} /><Ellipse cx={88} cy={30} rx={18} ry={9} /><Ellipse cx={232} cy={26} rx={24} ry={8} /></G><Path d="M0,160 Q160,144 320,160 V190 H0 Z" fill={`url(#${g}g)`} />
      {RINGS.map(([x, y], i) => <G key={x}><Ellipse cx={x + 3} cy={y} rx={9} ry={21} fill="none" stroke="#9A5B00" strokeWidth={4} /><Ellipse cx={x} cy={y} rx={9} ry={21} fill="none" stroke={['#F5A524', '#F28C28', '#E5484D'][i]} strokeWidth={4} /></G>)}</>;
    case 'fivestones': return <><Defs><Lin id={g + 'fsg'} a="#D7B58A" b="#A97B4C" /><Ball id={g + 'st'} a="#F2F0EC" b="#B3ADA3" c="#6B655C" /></Defs><Rect width={VW} height={VH} fill={`url(#${g}fsg)`} />{[0, 1, 2, 3].map(i => <Path key={i} d={`M0,${118 + i * 24} H320`} stroke="#8A5F35" strokeOpacity={0.35} />)}
      <Ellipse cx={162} cy={150} rx={104} ry={30} fill="#000" opacity={0.08} />{STONES.slice(had).map(([x, y]) => <Stone key={x} x={x} y={y} f={g + 'st'} />)}
      <Path d="M126,108 Q124,92 138,96 L148,102 Q160,108 176,102 L188,96 Q200,94 196,110 Q188,130 162,130 Q134,130 126,108 Z" fill="#8D5A3B" /><Path d="M138,106 Q160,118 186,106" stroke="#6B4027" strokeWidth={2} fill="none" /></>;
    case 'nondi': return <><Defs><Lin id={g + 'ndg'} a="#8C98A6" b="#5C6875" /></Defs><Rect width={VW} height={VH} fill={`url(#${g}ndg)`} /><Rect width={VW} height={58} fill="#CBB08A" /><Path d="M0,58 H320" stroke="#7E6A4C" strokeWidth={3} />{[0, 1, 2, 3, 4, 5, 6].map(i => <Path key={i} d={`M${i * 50 + 10},0 V56`} stroke="#A88C63" strokeOpacity={0.5} />)}
      {HOP.map(([x, y], i) => { const w = 24 - i * 0.9, h = 8.4 - i * 0.25, k = (y - 60) / 520; const side = (dx: number, dy: number) => `${x + dx * (1 + dy * k / 8)},${y + dy}`; return <Path key={y + '.' + x} d={`M${side(-w, -h)} L${side(w, -h)} L${side(w, h)} L${side(-w, h)} Z`} fill={i < had ? '#FFE08A' : '#fff'} fillOpacity={i < had ? 0.5 : 0.12} stroke="#fff" strokeWidth={2.4} strokeLinejoin="round" />; })}</>;
    case 'kancha': return <><Defs><RadialGradient id={g + 'kag'} cx="0.5" cy="0.45" r="0.75"><Stop offset="0" stopColor="#D9A871" /><Stop offset="1" stopColor="#9C6A38" /></RadialGradient></Defs><Rect width={VW} height={VH} fill={`url(#${g}kag)`} /><Ellipse cx={160} cy={98} rx={74} ry={56} fill="#000" fillOpacity={0.06} stroke="#FFF3DC" strokeWidth={3} strokeDasharray="10 4" />
      {MARBLES.map(([x, y], i) => (i < had ? null : <Marble key={i} x={x} y={y} i={i} />))}{Array.from({ length: Math.min(6, had) }, (_, i) => <Marble key={'w' + i} x={22 + (i % 3) * 19} y={150 + (i > 2 ? 20 : 0)} i={i} />)}</>;
    case 'carromtarget': case 'pocketcarrom': return <><Defs><Lin id={g + 'f'} a="#8A5229" b="#5A3014" /><Lin id={g + 'p'} a="#F4D9A8" b="#E2BC80" /></Defs><Rect width={VW} height={VH} fill="#3B4A5E" /><Rect x={68} y={10} width={184} height={176} rx={12} fill="#000" opacity={0.3} /><Rect x={68} y={6} width={184} height={176} rx={12} fill={`url(#${g}f)`} /><Rect x={78} y={16} width={164} height={156} rx={4} fill={`url(#${g}p)`} />
      {POCKETS.map(([x, y], i) => <Circle key={i} cx={x} cy={y} r={11} fill="#1B1210" />)}<Circle cx={160} cy={94} r={27} fill="none" stroke="#A3372B" strokeWidth={1.6} /><Circle cx={160} cy={94} r={9} fill="#A3372B" opacity={0.25} />
      {[[108, 141, 212, 141], [108, 153, 212, 153], [108, 47, 212, 47], [108, 35, 212, 35]].map(l => <Line key={l.join()} x1={l[0]} y1={l[1]} x2={l[2]} y2={l[3]} stroke="#7A4A22" strokeWidth={1.4} />)}
      {COINS.slice(0, id === 'carromtarget' ? 6 : 9).map(([x, y], i) => { const [c, e] = coinInk(id, i); return gone.includes(i) ? null : <Coin key={i} x={x} y={y} c={id === 'carromtarget' && i !== had ? '#F3E2BE' : c} e={id === 'carromtarget' && i !== had ? '#B99A62' : e} />; })}</>;
    case 'paperboat': return <><Defs><Lin id={g + 'pbw'} a="#8FCBE8" b="#3E86B8" /></Defs><Rect width={VW} height={VH} fill="#8E9A86" /><Path d="M0,60 Q80,48 160,60 T320,56 V160 Q240,170 160,158 T0,164 Z" fill="#5F6B58" /><Path d="M0,66 Q80,54 160,66 T320,62 V152 Q240,162 160,150 T0,156 Z" fill={`url(#${g}pbw)`} />
      {[82, 100, 124, 140].map((y, i) => <Path key={y} d={`M${i * 24},${y} q14,-6 28,0 t28,0 M${140 + i * 18},${y + 4} q14,-6 28,0 t28,0`} stroke="#fff" strokeOpacity={0.5} strokeWidth={1.6} fill="none" />)}
      {[[96, 84], [150, 138], [206, 82], [252, 136]].map(([x, y], i) => (i % 2 ? <Path key={x} d={`M${x - 12},${y} q12,-10 24,0 q-12,10 -24,0 z`} fill="#6FA342" stroke="#4B7A2A" /> : <G key={x}><Shade x={x} y={y + 6} w={15} /><Path d={`M${x - 13},${y + 4} q2,-14 13,-14 q12,1 13,14 z`} fill="#8B8F96" /><Path d={`M${x - 7},${y - 4} q6,-5 11,-2`} stroke="#C9CDD3" strokeWidth={2} fill="none" /></G>))}
      <Rect x={302} y={64} width={18} height={86} fill="#3A3F45" />{[76, 92, 108, 124, 140].map(y => <Line key={y} x1={304} y1={y} x2={320} y2={y} stroke="#9AA1A9" strokeWidth={4} />)}</>;
  }
}
/** What is thrown, drawn round 0,0. */
function Thrown({ id, g }: { id: SkillId; g: string }) {
  switch (id) {
    case 'gillidanda': return <><Path d="M-13,0 L-7,-4 H7 L13,0 L7,4 H-7 Z" fill="#B07A3F" /><Path d="M-7,-3 H7" stroke="#EBC48D" strokeWidth={1.6} /></>;
    case 'lattu': return <><Defs><LinearGradient id={g + 'ltb'} x1="0" y1="0" x2="1" y2="0"><Stop offset="0" stopColor="#F26B5E" /><Stop offset="0.4" stopColor="#D8383F" /><Stop offset="1" stopColor="#7E1620" /></LinearGradient></Defs><Path d="M-15,-8 Q-15,-17 0,-17 Q15,-17 15,-8 Q14,6 2,16 L0,21 L-2,16 Q-14,6 -15,-8 Z" fill={`url(#${g}ltb)`} /><Path d="M-15,-6 Q0,1 15,-6 M-12,3 Q0,9 12,3" stroke="#FFD166" strokeWidth={2.4} fill="none" /><Rect x={-2.5} y={-22} width={5} height={6} rx={2} fill="#6B4027" /></>;
    case 'paperplane': return <><Path d="M-18,-7 L20,0 L-12,3 Z" fill="#fff" /><Path d="M-12,3 L20,0 L-9,11 Z" fill="#C9D6E6" /><Path d="M-18,-7 L20,0 L-15,-1 Z" fill="#E8EFF7" /></>;
    case 'fivestones': return <><Defs><Ball id={g + 'sta'} a="#fff" b="#C7C0B4" c="#746D62" /></Defs><Path d="M-9,1 Q-8,-7 0,-7 Q9,-7 9,1 Q8,7 -1,7 Q-9,7 -9,1 Z" fill={`url(#${g}sta)`} /></>;
    case 'nondi': return <><Ellipse cy={2} rx={11} ry={4} fill="#000" opacity={0.25} /><Path d="M-4,0 L-3,-13 M4,-4 L3,-13" stroke="#33415C" strokeWidth={4} strokeLinecap="round" /><Path d="M-8,-11 L-5,-25 H5 L8,-11 Z" fill="#E4572E" /><Circle cy={-31} r={6} fill="#8D5A3B" /><Path d="M-6,-32 Q-6,-39 0,-39 Q6,-39 6,-32 Q0,-36 -6,-32 Z" fill="#1F1A17" /></>;
    case 'kancha': return <><Circle r={10} fill="#1E9E8F" /><Path d="M-7,4 Q0,-7 8,-2" stroke="#E9FFFB" strokeWidth={2.6} fill="none" /><Circle cx={-3.6} cy={-4} r={2.6} fill="#fff" opacity={0.9} /></>;
    case 'carromtarget': case 'pocketcarrom': return <><Circle cy={2.4} r={11} fill="#8FA3BF" /><Circle r={11} fill="#F4F7FB" /><Circle r={7} fill="none" stroke="#3E63DD" strokeWidth={1.6} /><Circle r={2.6} fill="#3E63DD" /></>;
    case 'paperboat': return <><Ellipse cy={11} rx={20} ry={4} fill="#000" opacity={0.18} /><Path d="M0,-18 L11,2 H-11 Z" fill="#fff" /><Path d="M0,-18 L11,2 H0 Z" fill="#D5DFEA" /><Path d="M-21,0 L21,0 L12,11 H-12 Z" fill="#F7FAFD" /><Path d="M-21,0 L0,5 L21,0 L12,11 H-12 Z" fill="#C7D3E0" /></>;
  }
}
const Moved = ({ id, had, g }: { id: SkillId; had: number; g: string }) => { if (id === 'fivestones') return <><Defs><Ball id={g + 'stb'} a="#F2F0EC" b="#B3ADA3" c="#6B655C" /></Defs><Path d="M-9,1 Q-8,-7 0,-7 Q9,-7 9,1 Q8,7 -1,7 Q-9,7 -9,1 Z" fill={`url(#${g}stb)`} /></>;
  if (id === 'kancha') return <Marble x={0} y={0} i={had} />; const [c, e] = coinInk(id, had); return <Coin x={0} y={0} c={c} e={e} />; };

const BOX = 84;
/** One small moving thing: its own picture, moved as a whole. */
const Mover = ({ keys, at, k, children }: { keys: Key[]; at: Animated.Value; k: number; children: React.ReactNode }) => { const t = keys.map(x => x.t), one = keys.length < 2;
  const go = (f: (x: Key) => number) => (one ? f(keys[0]) : at.interpolate({ inputRange: t, outputRange: keys.map(f) }));
  const r = one ? `${keys[0].r ?? 0}deg` : at.interpolate({ inputRange: t, outputRange: keys.map(x => `${x.r ?? 0}deg`) });
  return <Animated.View style={{ position: 'absolute', left: -BOX * k / 2, top: -BOX * k / 2, width: BOX * k, height: BOX * k, transform: [{ translateX: go(x => x.x * k) }, { translateY: go(x => x.y * k) }, { rotate: r }, { scale: go(x => x.s ?? 1) }] as any }}><Svg width={BOX * k} height={BOX * k} viewBox={`${-BOX / 2} ${-BOX / 2} ${BOX} ${BOX}`}>{children}</Svg></Animated.View>; };

export const SkillScene = memo(function SkillScene({ id, shot, width, label }: { id: SkillId; shot: Shot | null; width: number; label: string }) {
  const still = useReduceMotion(), g = useArtId('sk');
  const k = width / VW; const at = useRef(new Animated.Value(1)).current; const f = useMemo(() => (shot ? flight(id, shot) : null), [id, shot]); const had = shot?.had ?? 0;
  const seen = f?.b ? had + 1 : had;      // what b moves is no longer part of the ground
  const gone = (shot?.gone ?? Array.from({ length: had }, (_, i) => i)).concat(f?.b ? [shot?.pick ?? had] : []).join();
  const ground = useMemo(() => <Svg width={width} height={VH * k} viewBox={`0 0 ${VW} ${VH}`}><Ground g={g} id={id} had={seen} gone={gone ? gone.split(',').map(Number) : []} /></Svg>, [id, seen, gone, width, k, g]);
  useLayoutEffect(() => { if (!f || still) { at.setValue(1); return; } at.setValue(0); const run = Animated.timing(at, { toValue: 1, duration: f.ms, easing: Easing.linear, useNativeDriver: Platform.OS !== 'web' }); run.start(); return () => run.stop(); }, [f, still, at]);
  return <View testID={`game-${id}-scene`} accessible accessibilityRole="image" accessibilityLabel={label} style={{ width, height: VH * k, borderRadius: 16, overflow: 'hidden', alignSelf: 'center' }}>{ground}
    {f?.b ? <Mover keys={f.b} at={at} k={k}><Moved g={g + 'm'} id={id} had={shot?.pick ?? had} /></Mover> : null}
    <Mover keys={f?.a ?? [REST[id].a]} at={at} k={k}><Thrown g={g + 't'} id={id} /></Mover></View>;
});
