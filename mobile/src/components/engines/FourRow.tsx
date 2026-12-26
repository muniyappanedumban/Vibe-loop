// Chat game: four in a row (features.fourInRow, OFF). The board is the same in a chat (the server judges, chat_games.py) and against the phone.
import React, { useEffect, useMemo, useRef, useState } from 'react';
import { Animated, Pressable, Text, View, useWindowDimensions } from 'react-native';
import Svg, { Line, Path } from 'react-native-svg';
import { buzz } from '../../lib/comfort';
import { t as $t } from '../../lib/config';
import { COLS, ROWS, falls, fourOf, full, landing, newDisc, phonePlays, type Cells, type Skill } from '../../lib/fourRow';
import { useEngineRun } from '../../lib/engineRun';
import { useEngineValues } from '../../lib/socialEngines';
import { C, S, T } from '../../theme/tokens';
import { DUR } from '../../theme/motionTokens';
import { Btn, Chip } from '../UI';
import { Floaters, type FloatRef } from './Floaters';
const K = 'app.components.engines.FourRow.';
const DISC = [['#FFD23F', '#E6A800'], ['#FF4D6D', '#C9244A']];
const EMPTY: Cells = Array(COLS * ROWS).fill(null);
/** Who has which colour, so that nobody has to tell the two apart by colour alone: the discs of the second player carry a ring that is broken. */
export function Disc({ who, size }: { who: number; size: number }) { const [f, r] = DISC[who] ?? DISC[0]; return <View style={{ width: size, height: size, borderRadius: size / 2, backgroundColor: f, alignItems: 'center', justifyContent: 'center' }}><View style={{ width: size * 0.62, height: size * 0.62, borderRadius: size, borderWidth: Math.max(1.5, size * 0.085), borderColor: r, borderStyle: who ? 'dashed' : 'solid' }} /></View>; }

function Falling({ who, x, y, s, from }: { who: number; x: number; y: number; s: number; from: boolean }) {
  const u = useRef(new Animated.Value(from ? 0 : 1)).current; useEffect(() => { if (from) Animated.timing(u, { toValue: 1, duration: DUR.settle, easing: t => t, useNativeDriver: true }).start(); }, []);
  const steps = useMemo(() => Array.from({ length: 21 }, (_, i) => i / 20), []); const high = y * s + s;
  return <Animated.View style={{ position: 'absolute', left: x * s + s * 0.08, top: y * s + s * 0.08, transform: [{ translateY: u.interpolate({ inputRange: steps, outputRange: steps.map(v => (falls(v) - 1) * high) }) }] }}><Disc who={who} size={s * 0.84} /></Animated.View>;
}

export function FourBoard({ cells, turn, onDrop, width, names }: { cells: Cells; /** may I drop a disc now */ turn: boolean; onDrop: (column: number) => void; width: number; names?: string[] }) {
  const { still } = useEngineRun('fourInRow'); const s = (width - 12) / COLS, w = s * COLS, h = s * ROWS; const was = useRef<Cells>(cells); const fresh = newDisc(was.current, cells); useEffect(() => { was.current = cells; }, [cells]);
  const win = useMemo(() => fourOf(cells), [cells]); const [line, setLine] = useState(false); useEffect(() => { setLine(false); if (!win) return; const t = setTimeout(() => setLine(true), still ? 0 : 500); return () => clearTimeout(t); }, [win, still]);
  const front = useMemo(() => { let d = `M0 0H${w}V${h}H0Z`; const r = s * 0.4; for (let y = 0; y < ROWS; y++) for (let x = 0; x < COLS; x++) d += `M${x * s + s / 2 - r} ${y * s + s / 2}a${r} ${r} 0 1 0 ${r * 2} 0a${r} ${r} 0 1 0 ${-r * 2} 0Z`; return d; }, [s, w, h]);
  const mid = (i: number) => ({ x: (i % COLS) * s + s / 2, y: Math.floor(i / COLS) * s + s / 2 }); const a = win && mid(win.cells[0]), b = win && mid(win.cells[3]);
  const says = (x: number) => { const l = Array.from({ length: ROWS }, (_, y) => cells[(ROWS - 1 - y) * COLS + x]).filter(v => v != null).map(v => names?.[v as number] ?? (v ? $t(K + 'red', 'red') : $t(K + 'yellow', 'yellow'))); return $t(K + 'column', 'Column {n}, from the bottom: {a}').replace('{n}', String(x + 1)).replace('{a}', l.join(', ') || $t(K + 'empty', 'empty')); };
  return <View testID="four-board" style={{ width, padding: 6, borderRadius: 20, backgroundColor: '#2457D6', alignSelf: 'center' }}>
    <View style={{ width: w, height: h, overflow: 'hidden', borderRadius: 12, backgroundColor: '#173A99' }}>
      {cells.map((v, i) => (v == null ? null : <Falling key={`${i}:${v}`} who={v} x={i % COLS} y={Math.floor(i / COLS)} s={s} from={i === fresh && !still} />))}
      <View pointerEvents="none" style={{ position: 'absolute', left: 0, top: 0 }}><Svg width={w} height={h}><Path d={front} fill="#2457D6" fillRule="evenodd" />{line && a && b ? <Line x1={a.x} y1={a.y} x2={b.x} y2={b.y} stroke="#fff" strokeWidth={s * 0.18} strokeLinecap="round" /> : null}</Svg></View>
      <View style={{ position: 'absolute', left: 0, top: 0, right: 0, bottom: 0, flexDirection: 'row' }}>{Array.from({ length: COLS }, (_, x) => { const can = turn && !win && landing(cells, x) >= 0; return <Pressable key={x} accessibilityRole="button" accessibilityLabel={says(x)} accessibilityHint={can ? $t(K + 'drop', 'Drops your disc here') : undefined} accessibilityState={{ disabled: !can }} disabled={!can} onPress={() => { buzz(); onDrop(x); }} style={({ pressed }) => ({ flex: 1, backgroundColor: pressed ? 'rgba(255,255,255,.14)' : 'transparent' })} />; })}</View>
    </View>
  </View>;
}

/** Against the phone. Nothing leaves it. */
export function FourSolo() {
  const own = useEngineValues('fourInRow'); const { still } = useEngineRun('fourInRow'); const win = useWindowDimensions(); const width = Math.min(win.width - S.lg * 2, 420); const fly = useRef<FloatRef>(null);
  const [skill, setSkill] = useState<Skill>(own.fourSkill as Skill); const [cells, setCells] = useState<Cells>(EMPTY); const [turn, setTurn] = useState(0); const [won, setWon] = useState([0, 0]); const first = useRef(0);
  const end = useMemo(() => { const w = fourOf(cells); return w ? w.who : full(cells) ? 2 : -1; }, [cells]);
  const put = (x: number, who: number) => setCells(b => { const y = landing(b, x); if (y < 0 || fourOf(b)) return b; const n = [...b]; n[y * COLS + x] = who; return n; });
  useEffect(() => { if (end < 0) return; if (end < 2) setWon(w => w.map((n, i) => (i === end ? n + 1 : n))); if (end === 0 && !still) for (let i = 0; i < 24; i++) setTimeout(() => fly.current?.add(width * (0.1 + Math.random() * 0.8), width * 0.7, { n: 1, up: 200, side: 60 }), i * 30); }, [end]);
  useEffect(() => { if (turn !== 1 || end >= 0) return; const t = setTimeout(() => { put(phonePlays(cells, 1, skill), 1); setTurn(0); }, own.fourThink + 385); return () => clearTimeout(t); }, [turn, end, cells, skill]);
  const again = () => { first.current = 1 - first.current; setCells(EMPTY); setTurn(first.current); };
  const said = end === 0 ? $t(K + 'you_win', 'You win') : end === 1 ? $t(K + 'phone_wins', 'The phone wins') : end === 2 ? $t(K + 'draw', 'A draw') : turn ? $t(K + 'thinking', 'The phone thinks…') : $t(K + 'your_turn', 'Your turn. Tap a column.');
  const side = (who: number, name: string) => <View style={{ flexDirection: who ? 'row-reverse' : 'row', alignItems: 'center', gap: 8, opacity: end < 0 && turn !== who ? 0.55 : 1 }}><Disc who={who} size={30} /><Text style={T.small}>{name}</Text><Text style={T.h2}>{won[who]}</Text></View>;
  return <View style={{ gap: S.md }}>
    <View style={{ flexDirection: 'row', gap: S.sm }} accessibilityRole="radiogroup">{([['Easy', $t(K + 'easy', 'Easy')], ['Good', $t(K + 'good', 'Good')], ['Strong', $t(K + 'strong', 'Strong')]] as [Skill, string][]).map(([k, l]) => <Chip key={k} label={l} active={skill === k} onPress={() => setSkill(k)} />)}</View>
    <Text style={[T.h3, { textAlign: 'center' }]} accessibilityLiveRegion="polite">{said}</Text>
    <View><FourBoard cells={cells} turn={turn === 0 && end < 0} width={width} names={[$t(K + 'you', 'You'), $t(K + 'phone', 'Phone')]} onDrop={x => { put(x, 0); setTurn(1); }} /><Floaters ref={fly} engine="fourInRow" most={40} /></View>
    <View style={{ flexDirection: 'row', justifyContent: 'space-between' }}>{side(0, $t(K + 'you', 'You'))}{side(1, $t(K + 'phone', 'Phone'))}</View>
    {end >= 0 ? <Btn title={$t(K + 'again', 'Play again')} onPress={again} /> : <Text style={[T.small, { color: C.inkSoft, textAlign: 'center' }]}>{$t(K + 'friends', 'To play with a friend, open a chat and choose Games.')}</Text>}
  </View>;
}
