// Highway Dash, Signal Express and Akhada Bout: three small games for one person, drawn in code by us (owner, 16 Dec). Rules: lib/games16/arcade.ts.
// Switches: chatGames AND game_roadrace / game_railyard / game_akhada (OFF); age and minutes a day are the admin's (GET /games/arcade/{id}).
// The movement IS the game, so it runs with Reduce Motion too; a page left or put away stands still. No money, no prizes.
import AsyncStorage from '@react-native-async-storage/async-storage';
import { useIsFocused } from '@react-navigation/native';
import React, { useCallback, useEffect, useRef, useState } from 'react';
import { AppState, Pressable, Text, useWindowDimensions, View } from 'react-native';
import Svg, { Circle, Ellipse, G, Line, Path, Rect, Text as SText } from 'react-native-svg';
import { GameSound } from '../../components/GameSound';
import { OffNote } from '../../components/OffNote';
import { Btn, Header, Screen } from '../../components/UI';
import { call, useSession } from '../../lib/api';
import { t as $t, useConfig } from '../../lib/config';
import { istDay } from '../../lib/dropCalendar';
import { gamesOn } from '../../lib/games';
import { RAIL, RING, ROAD, answer, boutNew, boutStep, points, railNew, railStep, roadNew, roadStep, secondsLeft, steer, type Answer, type ArcadeRules, type Cue, type Other } from '../../lib/games16/arcade';
import { svgFace } from '../../theme/skylineFonts';
import { C, S, T } from '../../theme/tokens';

const K = 'app.screens.games16.Arcade.'; type Id = 'roadrace' | 'railyard' | 'akhada';
const clock = (s: number) => `${Math.floor(s / 60)}:${String(Math.floor(s % 60)).padStart(2, '0')}`;

/** May this person play it, and for how long today: the admin's answer, and the seconds counted on this phone. */
function useArcade(id: Id) {
  const on = useConfig(x => gamesOn(x.cfg.features) && (x.cfg.features as Record<string, unknown>)[`game_${id}`] === true); const me = useSession(s => s.activeId);
  const [rules, setRules] = useState<ArcadeRules | null>(null); const [err, setErr] = useState<string | null>(null); const [played, setPlayed] = useState(0); const sum = useRef({ ms: 0, saved: 0 });
  const key = `vl.arcade.${me}.${istDay(Date.now())}`;
  const load = useCallback(() => { setErr(null); call<ArcadeRules>('GET', `/games/arcade/${id}`).then(setRules).catch((e: any) => setErr(e?.message ?? $t(K + 'not_now', 'This game can\'t be opened right now.'))); }, [id]);
  useEffect(() => { if (on) load(); }, [on, load]);
  useEffect(() => { let live = true; AsyncStorage.getItem(key).then(v => { if (!live) return; const n = Number(v) || 0; sum.current = { ms: n * 1000, saved: n }; setPlayed(n); }).catch(() => {}); return () => { live = false; }; }, [key]);
  const tick = useCallback((ms: number) => { sum.current.ms += ms; const s = Math.floor(sum.current.ms / 1000); if (s > sum.current.saved) { sum.current.saved = s; setPlayed(s); AsyncStorage.setItem(key, String(s)).catch(() => {}); } }, [key]);
  return { on, rules, err, load, left: secondsLeft(rules, played), tick };
}
/** One step for every drawn frame while `run`. A long gap (a call, another app) counts as one short step. */
function useFrames(run: boolean, step: (ms: number) => void) {
  const f = useRef(step); f.current = step; const here = useIsFocused(); const [awake, setAwake] = useState(true);
  useEffect(() => { const a = AppState.addEventListener('change', s => setAwake(s === 'active')); return () => a.remove(); }, []);
  useEffect(() => { if (!run || !here || !awake) return; let id = 0, was = 0; const go = (t: number) => { if (was) f.current(Math.min(50, t - was)); was = t; id = requestAnimationFrame(go); }; id = requestAnimationFrame(go); return () => cancelAnimationFrame(id); }, [run, here, awake]);
}

type Say = { line: string; over: 'won' | 'lost' | null; overWord: string };
/** Title, rules of the admin, the board, Start and Play again: the same for all three. */
function Frame({ id, title, how, say, running, start, children, a }: { id: Id; title: string; how: string; say: Say; running: boolean; start: () => void; children: React.ReactNode; a: ReturnType<typeof useArcade> }) {
  const off = !a.on || a.rules?.why === 'off';
  if (off || a.rules?.why === 'age') return <Screen><Header title={title} /><OffNote text={off ? $t(K + 'off', 'This game is turned off by LoopVib.') : $t(K + 'age', 'This game is for people aged 18 and over. Your date of birth is in Settings.')} /></Screen>;
  if (a.err) return <Screen><Header title={title} /><Text accessibilityRole="alert" style={T.body}>{a.err}</Text><Btn title={$t(K + 'again_try', 'Try again')} onPress={a.load} style={{ marginTop: S.sm }} /></Screen>;
  const done = a.left === 0;
  return <Screen><Header title={title} /><View testID={`game-${id}`}>
    <View style={{ flexDirection: 'row', justifyContent: 'space-between', gap: S.sm, marginBottom: S.sm }}><Text style={[T.body, { flex: 1, fontWeight: '700' }]}>{say.line}</Text>{a.left != null ? <Text style={T.small}>{$t(K + 'left', 'Left today')} {clock(a.left)}</Text> : null}</View>
    {children}
    {running && !done ? null : <View style={{ marginTop: S.md }}>
      <Text accessibilityLiveRegion="polite" style={[say.over ? T.h3 : T.body, { textAlign: 'center', marginBottom: S.sm }]}>{done ? $t(K + 'enough', 'That is all the game time for today. See you tomorrow.') : say.over ? say.overWord : how}</Text>
      {done || !a.rules ? null : <Btn title={say.over ? $t(K + 'again', 'Play again') : $t(K + 'start', 'Start')} onPress={start} />}</View>}
  </View></Screen>;
}
const useBoard = () => { const { width } = useWindowDimensions(); return Math.min(width - 32, 420); };
const boardBox = { alignSelf: 'center' as const, borderRadius: 20, overflow: 'hidden' as const };
const hearts = (n: number, of: number) => `${n}/${of}`;

// ---------- Highway Dash ----------
const CAR: Record<Other['kind'], { w: number; h: number; c: string; roof: string }> = { auto: { w: 34, h: 46, c: '#F5B400', roof: '#2A2E3A' }, bus: { w: 44, h: 92, c: '#E5484D', roof: '#F7D9DA' }, lorry: { w: 44, h: 80, c: '#F08A24', roof: '#FFE3C2' } };
function Vehicle({ x, y, w, h, c, roof, mine, dim }: { x: number; y: number; w: number; h: number; c: string; roof: string; mine?: boolean; dim?: boolean }) {
  return <G opacity={dim ? 0.45 : 1}><Rect x={x - w / 2 - 3} y={y - h / 2 + 8} width={w + 6} height={10} rx={3} fill="#151A28" /><Rect x={x - w / 2 - 3} y={y + h / 2 - 18} width={w + 6} height={10} rx={3} fill="#151A28" />
    <Rect x={x - w / 2} y={y - h / 2} width={w} height={h} rx={mine ? 14 : 8} fill={c} /><Rect x={x - w / 2 + 6} y={y - h / 2 + (mine ? 16 : 8)} width={w - 12} height={mine ? 14 : h - 24} rx={5} fill={roof} />
    <Circle cx={x - w / 2 + 8} cy={mine ? y - h / 2 + 5 : y + h / 2 - 5} r={3} fill={mine ? '#FFF4C2' : '#FF8A80'} /><Circle cx={x + w / 2 - 8} cy={mine ? y - h / 2 + 5 : y + h / 2 - 5} r={3} fill={mine ? '#FFF4C2' : '#FF8A80'} /></G>;
}
export function GameRoad() {
  const a = useArcade('roadrace'); const W = useBoard(), H = Math.round(W * 1.15); const [s, setS] = useState(roadNew); const [run, setRun] = useState(false); const x = useRef(1);
  useFrames(run && !s.over && a.left !== 0, ms => { a.tick(ms); x.current += (s.lane - x.current) * Math.min(1, ms / 70); setS(v => roadStep(v, ms, Math.random)); });
  useEffect(() => { if (s.over) setRun(false); }, [s.over]);
  const lane = (l: number) => W * (0.22 + 0.28 * l), mineY = H - 62, py = (H - 62) / ROAD.see; const go = (by: -1 | 1) => { if (run) setS(v => steer(v, by)); }; const dash = (s.dist * py) % 60;
  return <Frame id="roadrace" a={a} title={$t(K + 'road', 'Highway Dash')} how={$t(K + 'road_how', 'Tap the left or right side of the road to change lanes. Three bumps and the car stops.')} running={run} start={() => { x.current = 1; setS(roadNew()); setRun(true); }}
    say={{ line: `${Math.round(s.dist)} / ${ROAD.length} m   ${$t(K + 'bumps_left', 'Bumps left')} ${hearts(s.lives, ROAD.lives)}`, over: s.over, overWord: s.over === 'won' ? $t(K + 'road_won', 'You reached the end of the road.') : `${$t(K + 'road_lost', 'The car needs a rest. You drove')} ${Math.round(s.dist)} m` }}>
    <GameSound key="roadrace" cues={[['move', s.lane], ['hit', s.bumps], ['win', s.over === 'won' ? 1 : 0]]} />
    <View style={[boardBox, { width: W, height: H }]}><Svg width={W} height={H}>
      <Rect width={W} height={H} fill="#E7C08A" /><Rect x={W * 0.08} width={W * 0.84} height={H} fill="#454C61" />
      {Array.from({ length: Math.ceil(H / 60) + 1 }, (_, i) => <G key={i}><Rect x={W * 0.36 - 2} y={i * 60 - 60 + dash} width={4} height={28} rx={2} fill="#FFFFFF" opacity={0.8} /><Rect x={W * 0.64 - 2} y={i * 60 - 60 + dash} width={4} height={28} rx={2} fill="#FFFFFF" opacity={0.8} />
        <Circle cx={W * 0.035} cy={i * 60 - 30 + dash} r={7} fill="#B9743C" /><Circle cx={W * 0.965} cy={i * 60 - 60 + dash} r={7} fill="#B9743C" /></G>)}
      {ROAD.length - s.dist < ROAD.see ? <G>{Array.from({ length: 12 }, (_, i) => <Rect key={i} x={W * 0.08 + i * W * 0.07} y={mineY - (ROAD.length - s.dist) * py - 12} width={W * 0.07} height={12} fill={i % 2 ? '#FFFFFF' : '#1A1F2E'} />)}</G> : null}
      {s.others.map(o => { const c = CAR[o.kind]; return <Vehicle key={o.id} x={lane(o.lane)} y={mineY - o.z * py} w={c.w} h={c.h} c={c.c} roof={c.roof} />; })}
      <Vehicle mine x={lane(x.current)} y={mineY} w={40} h={68} c="#1F5CFF" roof="#CFE0FF" dim={s.safe > 0 && Math.floor(s.safe / 130) % 2 === 0} />
    </Svg>
      <View style={{ position: 'absolute', left: 0, right: 0, top: 0, bottom: 0, flexDirection: 'row' }}>{([-1, 1] as const).map(by => <Pressable key={by} testID={`road-${by}`} accessibilityRole="button" accessibilityLabel={by < 0 ? $t(K + 'lane_left', 'One lane to the left') : $t(K + 'lane_right', 'One lane to the right')} onPressIn={() => go(by)} style={{ flex: 1 }} />)}</View></View>
  </Frame>;
}

// ---------- Signal Express ----------
const PLAT = ['#1F5CFF', '#E5484D', '#F5A524'];
export function GameRail() {
  const a = useArcade('railyard'); const W = useBoard(), H = Math.round(W * 0.78); const [s, setS] = useState(railNew); const [run, setRun] = useState(false);
  useFrames(run && !s.over && a.left !== 0, ms => { a.tick(ms); setS(v => railStep(v, ms, Math.random)); }); useEffect(() => { if (s.over) setRun(false); }, [s.over]);
  const X = (x: number) => W * (0.03 + 0.83 * x), y0 = H * 0.5, Y = [H * 0.2, H * 0.5, H * 0.82]; const B = 0.09;      // how long a bend is
  const mix = (from: number, to: number, x: number, at: number) => from + (to - from) * Math.max(0, Math.min(1, (x - at) / B));
  const at = (x: number, p?: 0 | 1, q?: 0 | 1) => (p === undefined ? y0 : p === 0 ? mix(y0, Y[0], x, RAIL.a) : q === undefined ? mix(y0, H * 0.64, x, RAIL.a) : mix(H * 0.64, q === 0 ? Y[1] : Y[2], x, RAIL.b));
  const track = (p: 0 | 1, q: 0 | 1 | undefined, from: number, to: number) => { const pts = Array.from({ length: 25 }, (_, i) => from + (to - from) * i / 24); return pts.map((x, i) => `${i ? 'L' : 'M'}${X(x)},${at(x, x < RAIL.a ? undefined : p, x < RAIL.b ? undefined : q)}`).join(' '); };
  const Way = ({ d, on }: { d: string; on: boolean }) => <><Path d={d} stroke="#8A6A4B" strokeWidth={13} strokeDasharray="3 8" fill="none" /><Path d={d} stroke={on ? '#1A2A5E' : '#A9B2C9'} strokeWidth={on ? 5 : 3} fill="none" /></>;
  const tap = (k: 'a' | 'b') => { if (run) setS(v => points(v, k)); };
  const sides = { a: s.a ? $t(K + 'down', 'down') : $t(K + 'up', 'up'), b: s.b ? $t(K + 'down', 'down') : $t(K + 'up', 'up') };
  return <Frame id="railyard" a={a} title={$t(K + 'rail', 'Signal Express')} how={$t(K + 'rail_how', 'Each train shows the number of its platform. Tap the two points to set the way before it gets there.')} running={run} start={() => { setS(railNew()); setRun(true); }}
    say={{ line: `${$t(K + 'trains_in', 'Trains in')} ${s.right}/${RAIL.trains}   ${$t(K + 'mistakes_left', 'Mistakes left')} ${hearts(s.lives, RAIL.lives)}`, over: s.over, overWord: s.over === 'won' ? `${$t(K + 'rail_won', 'The last train is in. At the right platform:')} ${s.right}/${RAIL.trains}` : `${$t(K + 'rail_lost', 'Too many trains at the wrong platform. Right ones:')} ${s.right}` }}>
    <GameSound key="railyard" cues={[['move', s.a + s.b], ['point', s.right], ['out', RAIL.lives - s.lives], ['win', s.over === 'won' ? 1 : 0]]} />
    <View style={[boardBox, { width: W, height: H }]}><Svg width={W} height={H}><Rect width={W} height={H} fill="#EAD9BD" /><Path d={`M0,${H * 0.12} Q${W * 0.3},${H * 0.02} ${W},${H * 0.1} V0 H0 Z`} fill="#BFD6F2" />
      <Way d={track(0, undefined, RAIL.a, 1)} on={s.a === 0} /><Way d={track(1, 0, RAIL.b, 1)} on={s.a === 1 && s.b === 0} /><Way d={track(1, 1, RAIL.b, 1)} on={s.a === 1 && s.b === 1} /><Way d={track(1, 0, RAIL.a, RAIL.b)} on={s.a === 1} /><Way d={track(0, undefined, 0, RAIL.a)} on />
      {Y.map((y, i) => <G key={i}><Rect x={W * 0.86} y={y - 17} width={W * 0.12} height={34} rx={8} fill={PLAT[i]} /><SText x={W * 0.92} y={y + 7} fontSize={20} fontWeight="700" fontFamily={svgFace() ?? 'sans-serif'} textAnchor="middle" fill={i === 2 ? '#1A1F2E' : '#fff'}>{i + 1}</SText></G>)}
      {s.trains.map(t => [2, 1, 0].map(c => { const x = t.x - c * 0.075; if (x < -0.02) return null; const y = at(x, x < RAIL.a ? undefined : t.a, x < RAIL.b ? undefined : t.b);
        return <G key={`${t.id}-${c}`}><Rect x={X(x) - 13} y={y - 14} width={25} height={24} rx={c ? 5 : 9} fill={PLAT[t.want]} stroke="#FFFFFF" strokeWidth={1.5} />{c ? <Rect x={X(x) - 8} y={y - 8} width={15} height={7} rx={2} fill="#FFFFFF" opacity={0.85} /> : <SText x={X(x)} y={y + 5} fontSize={15} fontWeight="700" fontFamily={svgFace() ?? 'sans-serif'} textAnchor="middle" fill={t.want === 2 ? '#1A1F2E' : '#fff'}>{t.want + 1}</SText>}</G>; }))}
    </Svg>
      {(['a', 'b'] as const).map(k => { const x = X(k === 'a' ? RAIL.a : RAIL.b) - 28, y = (k === 'a' ? y0 : H * 0.64) - 28; return <Pressable key={k} testID={`rail-${k}`} accessibilityRole="button" accessibilityLabel={`${k === 'a' ? $t(K + 'first', 'First points') : $t(K + 'second', 'Second points')}: ${sides[k]}`} onPress={() => tap(k)}
        style={{ position: 'absolute', left: x, top: y, width: 56, height: 56, borderRadius: 28, alignItems: 'center', justifyContent: 'center', backgroundColor: 'rgba(255,255,255,.55)', borderWidth: 3, borderColor: '#1A2A5E' }}>
        <View style={{ width: 26, height: 6, borderRadius: 3, backgroundColor: '#1A2A5E', transform: [{ rotate: s[k] ? '38deg' : '-38deg' }] }} /></Pressable>; })}</View>
  </Frame>;
}

// ---------- Akhada Bout ----------
/** A wrestler of our own: lean is how far the body tips (forward for a rush), low is how deep the knees bend. */
function Wrestler({ x, y, face, lean, low, band, skin, hair }: { x: number; y: number; face: 1 | -1; lean: number; low: number; band: string; skin: string; hair: string }) {
  const hip = -40 + low * 16, dx = lean * 26, top = hip - 40 + low * 8; const limb = (x1: number, y1: number, x2: number, y2: number, w = 11) => <Line x1={x1} y1={y1} x2={x2} y2={y2} stroke={skin} strokeWidth={w} strokeLinecap="round" />;
  return <G transform={`translate(${x},${y}) scale(${face},1)`}><Ellipse cx={0} cy={2} rx={30} ry={6} fill="#7A3F1D" opacity={0.35} />
    {limb(-4, hip, -20 - low * 6, hip / 2)}{limb(-20 - low * 6, hip / 2, -18, 0)}{limb(6, hip, 20 + low * 8, hip / 2)}{limb(20 + low * 8, hip / 2, 18, 0)}
    <Path d={`M-12,${hip + 4} L12,${hip + 4} L${dx + 17},${top + 4} L${dx - 17},${top + 4} Z`} fill={skin} stroke={skin} strokeWidth={10} strokeLinejoin="round" /><Rect x={-17} y={hip - 4} width={34} height={17} rx={6} fill={band} />
    {limb(dx + 14, top + 6, dx + 36, top + 20 + low * 12, 10)}{limb(dx - 12, top + 8, dx + 26, top + 30 + low * 12, 10)}<Circle cx={dx + 6} cy={top - 17} r={14} fill={skin} /><Path d={`M${dx - 9},${top - 18} a15,15 0 0,1 29,-5 q-14,-2 -29,5 z`} fill={hair} /></G>;
}
export function GameAkhada() {
  const a = useArcade('akhada'); const W = useBoard(), H = Math.round(W * 0.8); const [s, setS] = useState(boutNew); const [run, setRun] = useState(false);
  useFrames(run && !s.over && a.left !== 0, ms => { a.tick(ms); setS(v => boutStep(v, ms, Math.random)); }); useEffect(() => { if (s.over) setRun(false); }, [s.over]);
  const CUE: Record<Cue, string> = { rush: $t(K + 'rush', 'A rush!'), lean: $t(K + 'lean', 'Leaning back!'), low: $t(K + 'low', 'A low grab!') };
  const DO: [Answer, string][] = [['side', $t(K + 'side', 'Side step')], ['push', $t(K + 'push', 'Push')], ['hold', $t(K + 'hold', 'Hold down')]];
  const LAST = { great: $t(K + 'great', 'Quick! Two steps back for them.'), good: $t(K + 'good', 'Good. One step back for them.'), late: $t(K + 'late', 'Too late. One step back for you.'), wrong: $t(K + 'wrong', 'Wrong move. One step back for you.') };
  const mid = W / 2 + s.pos * (W * 0.075), ground = H * 0.78, gone = s.cue ? 1 - s.left / s.full : 0; const cue = s.cue; const lean = cue === 'rush' ? 0.7 + gone * 0.5 : cue === 'lean' ? -0.7 : 0, low = cue === 'low' ? 1 : 0;
  const word = !run ? '' : cue ? CUE[cue] : s.last ? LAST[s.last] : $t(K + 'ready', 'Ready…');
  return <Frame id="akhada" a={a} title={$t(K + 'akhada', 'Akhada Bout')} how={$t(K + 'akhada_how', 'Rush: side step. Leaning back: push. Low grab: hold down. Out of the ring loses the round.')} running={run} start={() => { setS(boutNew()); setRun(true); }}
    say={{ line: `${$t(K + 'you', 'You')} ${s.mine} : ${s.theirs} ${$t(K + 'them', 'Raghu')}   ${$t(K + 'first_to', 'first to')} ${RING.rounds}`, over: s.over, overWord: s.over === 'won' ? $t(K + 'bout_won', 'You win the bout. You both shake hands.') : $t(K + 'bout_lost', 'Raghu wins the bout. You both shake hands.') }}>
    <GameSound key="akhada" cues={[['move', s.turns], ['point', s.mine], ['out', s.theirs], ['win', s.over === 'won' ? 1 : 0]]} />
    <View style={[boardBox, { width: W, height: H }]}><Svg width={W} height={H}><Rect width={W} height={H} fill="#F3D9B1" /><Rect y={H * 0.34} width={W} height={H * 0.1} fill="#D9A566" />{[0.1, 0.3, 0.5, 0.7, 0.9].map((f, i) => <G key={f}><Circle cx={W * f} cy={H * 0.29} r={10} fill={['#7B4A2B', '#A8693F', '#8D5A3B', '#7B4A2B', '#A8693F'][i]} /><Rect x={W * f - 14} y={H * 0.33} width={28} height={18} rx={8} fill={['#1F5CFF', '#E5484D', '#7C5CBF', '#F08A24', '#1F5CFF'][i]} /></G>)}
      <Path d={`M0,0 H${W} V14 ${Array.from({ length: 10 }, (_, i) => `L${W - (i + 0.5) * W / 10},${30} L${W - (i + 1) * W / 10},14`).join(' ')} Z`} fill="#E5484D" />
      <Ellipse cx={W / 2} cy={ground + 8} rx={W * 0.46} ry={H * 0.15} fill="#B4632F" /><Ellipse cx={W / 2} cy={ground + 6} rx={W * 0.43} ry={H * 0.13} fill="#C97B43" />{Array.from({ length: RING.edge * 2 + 1 }, (_, i) => i - RING.edge).map(i => <Circle key={i} cx={W / 2 + i * W * 0.075} cy={H * 0.95} r={i === s.pos ? 6 : 3} fill={i === s.pos ? '#1F5CFF' : '#8A4A22'} />)}
      <Wrestler x={mid - 46} y={ground} face={1} lean={s.last === 'great' && !cue ? 0.6 : 0.15} low={0.15} band="#1F5CFF" skin="#A8693F" hair="#20160F" />
      <Wrestler x={mid + 46} y={ground} face={-1} lean={lean} low={low} band="#E5484D" skin="#7B4A2B" hair="#20160F" /></Svg>
      <View pointerEvents="none" style={{ position: 'absolute', top: H * 0.1, left: 0, right: 0, alignItems: 'center' }}>{word ? <Text accessibilityLiveRegion="assertive" style={{ backgroundColor: cue ? '#122A83' : 'rgba(255,255,255,.9)', color: cue ? '#fff' : '#1A1F2E', fontSize: cue ? 20 : 14, fontWeight: '800', paddingHorizontal: 14, paddingVertical: 6, borderRadius: 14, overflow: 'hidden' }}>{word}</Text> : null}</View></View>
    <View style={{ height: 8, borderRadius: 4, backgroundColor: C.line, marginTop: S.sm, overflow: 'hidden' }}><View style={{ height: 8, width: `${cue ? Math.round(100 - gone * 100) : 0}%`, backgroundColor: C.violet }} /></View>
    <View style={{ flexDirection: 'row', gap: S.sm, marginTop: S.sm }}>{DO.map(([k, l]) => <Pressable key={k} testID={`bout-${k}`} accessibilityRole="button" accessibilityState={{ disabled: !cue }} onPress={() => setS(v => answer(v, k))} style={{ flex: 1, minHeight: 64, borderRadius: 18, alignItems: 'center', justifyContent: 'center', padding: 6, backgroundColor: C.surface, borderWidth: 2, borderColor: cue ? C.violet : C.line }}><Text style={[T.body, { fontWeight: '800', textAlign: 'center' }]}>{l}</Text></Pressable>)}</View>
  </Frame>;
}
