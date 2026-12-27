// The board of Ashta Chamma and Chowka Bara, drawn here in code (no picture file): wood, raised squares, crossed safe squares, the way as a thin line, a home in the middle, and round pawns
// that walk square by square. The board itself is drawn once; a pawn moves as a transform. With Reduce Motion it stands at once where it goes. The rules are in lib/games5/race.ts.
import React, { memo, useLayoutEffect, useMemo, useRef } from 'react';
import { Animated, Easing, Platform, Pressable, View } from 'react-native';
import Svg, { Circle, Defs, Ellipse, G, Line, LinearGradient, Path, RadialGradient, Rect, Stop } from 'react-native-svg';
import { useArtId } from '../lib/artId';
import { useReduceMotion } from '../lib/motion';
import { DUR } from '../theme/motionTokens';
import { RACE, type Race, type RaceId } from '../lib/games5/race';
import { BOARD, cellOf, crowd, walk } from '../lib/games5/raceBoard';

const U = 40, EDGE = 10;
const Pawn = ({ c, size }: { c: string; size: number }) => { const id = useArtId('pw'); return <Svg width={size} height={size} viewBox="-20 -24 40 40"><Defs><RadialGradient id={id} cx="0.35" cy="0.28" r="0.8"><Stop offset="0" stopColor="#fff" stopOpacity={0.85} /><Stop offset="0.35" stopColor={c} /><Stop offset="1" stopColor={c} /></RadialGradient></Defs>
  <Ellipse cx={2} cy={11} rx={14} ry={4} fill="#000" opacity={0.28} /><Path d="M-12,9 Q-10,2 -5,-4 H5 Q10,2 12,9 Q0,15 -12,9 Z" fill={c} /><Path d="M4,-4 H5 Q10,2 12,9 Q8,11.5 3,12 Z" fill="#000" opacity={0.18} /><Circle cy={-10} r={8.5} fill={`url(#${id})`} /><Circle cy={-10} r={8.5} fill="none" stroke="#000" strokeOpacity={0.22} /></Svg>; };
/** A pawn as a small sign beside the board (waiting outside, or done). */
export const PawnMark = Pawn;

const Wood = memo(function Wood({ id, size, colors, players }: { id: RaceId; size: number; colors: string[]; players: number }) {
  const g = useArtId('rb');
  const { n, way } = BOARD[id], len = RACE[id].len, W = n * U + EDGE * 2, mid = EDGE + (n * U) / 2, c = (v: number) => EDGE + v * U; const starts = colors.slice(0, players).map((_, p) => cellOf(id, players, p, 0)!);
  return <Svg width={size} height={size} viewBox={`0 0 ${W} ${W}`}><Defs><LinearGradient id={g + 'w'} x1="0" y1="0" x2="1" y2="1"><Stop offset="0" stopColor="#A9713D" /><Stop offset="1" stopColor="#6E4120" /></LinearGradient><LinearGradient id={g + 'q'} x1="0" y1="0" x2="0" y2="1"><Stop offset="0" stopColor="#FBEBCB" /><Stop offset="1" stopColor="#E9CD9A" /></LinearGradient><LinearGradient id={g + 'v'} x1="0" y1="0" x2="0" y2="1"><Stop offset="0" stopColor="#F9D27E" /><Stop offset="1" stopColor="#E3A93C" /></LinearGradient></Defs>
    <Rect width={W} height={W} rx={14} fill={`url(#${g}w)`} /><Rect x={3} y={3} width={W - 6} height={W - 6} rx={12} fill="none" stroke="#fff" strokeOpacity={0.18} strokeWidth={1.5} />
    {way.map(([x, y], i) => { const safe = RACE[id].safe.includes(i), st = starts.findIndex(q => q[0] === x && q[1] === y); return <G key={i}><Rect x={c(x) + 1.5} y={c(y) + 3} width={U - 3} height={U - 3} rx={5} fill="#000" opacity={0.28} /><Rect x={c(x) + 1.5} y={c(y) + 1} width={U - 3} height={U - 3} rx={5} fill={`url(#${g}${safe ? 'v' : 'q'})`} />
      {safe ? <Path d={`M${c(x) + 9},${c(y) + 8.5} l22,22 m0,-22 l-22,22`} stroke="#8A4B12" strokeOpacity={0.55} strokeWidth={2.4} strokeLinecap="round" /> : null}{st >= 0 ? <Rect x={c(x) + 3.5} y={c(y) + 3} width={U - 7} height={U - 7} rx={4} fill="none" stroke={colors[st]} strokeWidth={3} /> : null}</G>; })}
    <Path d={way.map(([x, y], i) => `${i ? 'L' : 'M'}${c(x) + U / 2},${c(y) + U / 2}`).join(' ') + ' Z'} fill="none" stroke="#8A4B12" strokeOpacity={0.28} strokeWidth={2} strokeDasharray="2 5" strokeLinecap="round" />
    {[0, Math.floor(len / 4), Math.floor(len / 2), Math.floor((len * 3) / 4)].map(i => { const a = way[i], b = way[(i + 1) % len], x = c((a[0] + b[0]) / 2) + U / 2, y = c((a[1] + b[1]) / 2) + U / 2, d = Math.atan2(b[1] - a[1], b[0] - a[0]) * 180 / Math.PI; return <Path key={i} d="M-3,-4 L4,0 L-3,4 Z" fill="#8A4B12" opacity={0.7} transform={`translate(${x},${y}) rotate(${d})`} />; })}
    <Rect x={mid - U / 2 + 1} y={mid - U / 2 + 1} width={U - 2} height={U - 2} rx={7} fill="#4A2A14" /><G transform={`translate(${mid},${mid})`}><Circle r={14} fill="#F9D27E" />{Array.from({ length: 8 }, (_, i) => <Ellipse key={i} cy={-8} rx={3} ry={6} fill="#D8383F" transform={`rotate(${i * 45})`} />)}<Circle r={3.5} fill="#4A2A14" /></G></Svg>;
});

function Walker({ r, p, k, unit, edge, color, free, onPress }: { r: Race; p: number; k: number; unit: number; edge: number; color: string; free: boolean; onPress: () => void }) {
  const still = useReduceMotion(), st = r.pawns[p][k], was = useRef(st), pos = useRef(new Animated.ValueXY({ x: 0, y: 0 })).current; const { i, of } = crowd(r, p, k), size = unit * (of > 2 ? 0.7 : 0.88);
  const ox = of > 1 ? (i % 2 ? 1 : -1) * unit * 0.16 : 0, oy = of > 2 ? (i > 1 ? 1 : -1) * unit * 0.13 : 0; const spot = (c: readonly [number, number]) => ({ x: edge + (c[0] + 0.5) * unit - size / 2 + ox, y: edge + (c[1] + 0.5) * unit - size / 2 + oy });
  useLayoutEffect(() => { const way = walk(r.id, r.players, p, was.current, st), moved = was.current !== st; was.current = st; if (!way.length) return; const end = spot(way[way.length - 1]);
    if (still || !moved || way.length === 1) { pos.setValue(end); return; }
    const run = Animated.sequence(way.map(c => Animated.timing(pos, { toValue: spot(c), duration: DUR.micro, easing: Easing.inOut(Easing.quad), useNativeDriver: Platform.OS !== 'web' }))); run.start(({ finished }) => { if (!finished) pos.setValue(end); }); return () => run.stop();
  }, [st, unit, ox, oy, size, still]);
  if (st < 0) return null;
  return <Animated.View style={{ position: 'absolute', left: 0, top: 0, width: size, height: size, zIndex: free ? 2 : 1, transform: pos.getTranslateTransform() }} pointerEvents={free ? 'auto' : 'none'}><Pressable accessible={false} importantForAccessibility="no" tabIndex={-1} disabled={!free} hitSlop={4} onPress={onPress}><Pawn c={color} size={size} /></Pressable></Animated.View>;
}

/** The board with every pawn that is in the game. The same pawns are buttons with names in the rows beside it, so the board says only where they are. */
export function RaceBoard({ r, colors, width, canMove, onPawn, label }: { r: Race; colors: string[]; width: number; canMove: boolean; onPawn: (k: number) => void; label: string }) {
  const n = BOARD[r.id].n, k = width / (n * U + EDGE * 2), wood = useMemo(() => <Wood id={r.id} size={width} colors={colors} players={r.players} />, [r.id, width, colors, r.players]);
  return <View testID={`game-${r.id}-scene`} style={{ width, height: width, alignSelf: 'center' }}><View accessible accessibilityRole="image" accessibilityLabel={label}>{wood}</View>
    {r.pawns.map((ps, p) => ps.map((_, i) => <Walker key={`${p}.${i}`} r={r} p={p} k={i} unit={U * k} edge={EDGE * k} color={colors[p]} free={canMove && p === r.turn && ps[i] < RACE[r.id].len} onPress={() => onPawn(i)} />))}</View>;
}

/** The four shells of a throw: open ones show their slit. */
export const Cowries = ({ open, size = 34 }: { open: number; size?: number }) => <View accessible={false} importantForAccessibility="no-hide-descendants" style={{ flexDirection: 'row', gap: 6, justifyContent: 'center' }}>{[0, 1, 2, 3].map(i => <Svg key={i} width={size} height={size} viewBox="-20 -20 40 40"><Ellipse cx={1.5} cy={13} rx={11} ry={3.5} fill="#000" opacity={0.22} /><G transform={`rotate(${[-14, 9, -5, 16][i]})`}><Path d="M0,-16 Q13,-13 12,1 Q10,15 0,16 Q-10,15 -12,1 Q-13,-13 0,-16 Z" fill={i < open ? '#FFF6E4' : '#E8CFA2'} stroke="#A98658" strokeWidth={1.2} />
  {i < open ? <><Path d="M0,-12 Q3.5,0 0,12 Q-3.5,0 0,-12 Z" fill="#7A4A22" />{[-7, -3, 1, 5].map(y => <Line key={y} x1={-5} y1={y} x2={5} y2={y} stroke="#C9A775" strokeWidth={1} />)}</> : <Path d="M-6,-8 Q0,-13 5,-8" stroke="#fff" strokeOpacity={0.8} strokeWidth={2.4} strokeLinecap="round" fill="none" />}</G></Svg>)}</View>;
