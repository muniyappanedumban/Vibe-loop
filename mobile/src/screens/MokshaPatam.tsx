// R75 showcase: Moksha Patam, the traditional Indian snakes-and-ladders, drawn in code (react-native-svg): a painted board, our own
// snake "Naga" and ladders, a lotus at 100, player tokens with the real person's name and initial, a rolling die, hop-by-hop moves and a
// win celebration. Reduce Motion: moves and the die change at once. Same rules and switch as before (game_snakeladder, OFF by default).
import { sayWith } from '../lib/sayWith';
import { readOn } from '../lib/contrast';
import { svgFace } from '../theme/skylineFonts';
import { skyTint } from '../theme/skylineTheme';
import { t as $t } from '../lib/config';
import React, { useEffect, useMemo, useRef, useState } from 'react';
import { View, Text, Pressable, Animated, useWindowDimensions } from 'react-native';
import Svg, { Rect, Text as SText, Path, Line, Circle, G, Defs, LinearGradient, Stop, Ellipse } from 'react-native-svg';
import { Screen, Header, Btn } from '../components/UI';
import { OffNote } from '../components/OffNote';
import { FindPlayer } from '../components/FindPlayer';
import { GamePlayers } from '../components/GamePlayers';
import { GameSound } from '../components/GameSound';
import { PlayAgain } from '../components/PlayAgain';
import { GameOpponent } from '../components/GameOpponent';
import { C, T, S } from '../theme/tokens';
import { useConfig } from '../lib/config';
import { useSession } from '../lib/api';
import { gamesOn } from '../lib/games';
import { useMatch } from '../lib/useMatch';
import { slFrom, type SLServer, slNew, slMove, JUMPS, type SL } from '../lib/games5/snakeLadder';
import { cellXY, hopPath, snakePath, ladder, isDark } from '../lib/games5/mokshaGeo';
import { useReduceMotion, Celebrate, Fx, useMotion } from '../lib/motion';
import { DUR, EASE } from '../theme/motionTokens';

const SAFFRON = '#F4A62A', CREAM = '#FFF3DC', TERRA = '#C8553D', LEAF = '#2F8F5B', INDIGO = '#2B2D6E';
const TOKEN = ['#3E63DD', '#E5484D', '#30A46C', '#B05CE0'].map(c => readOn(c, '#FFFFFF'));   // dark enough for the white letter on it
const PIPS: Record<number, [number, number][]> = { 1: [[1, 1]], 2: [[0, 0], [2, 2]], 3: [[0, 0], [1, 1], [2, 2]], 4: [[0, 0], [2, 0], [0, 2], [2, 2]], 5: [[0, 0], [2, 0], [1, 1], [0, 2], [2, 2]], 6: [[0, 0], [2, 0], [0, 1], [2, 1], [0, 2], [2, 2]] };

export function Die({ n, spin }: { n: number; spin: Animated.Value }) {
  const rot = spin.interpolate({ inputRange: [0, 1], outputRange: ['0deg', '360deg'] });
  return <Animated.View style={{ transform: [{ rotate: rot }] }} accessibilityLabel={`Die shows ${n}`}>
    <Svg width={64} height={64} viewBox="0 0 64 64"><Rect x={4} y={4} width={56} height={56} rx={14} fill="#fff" stroke={INDIGO} strokeWidth={3} />
      {PIPS[n].map(([c, r], i) => <Circle key={i} cx={18 + c * 14} cy={18 + r * 14} r={5} fill={n === 1 ? TERRA : INDIGO} />)}</Svg></Animated.View>;
}

/** Our own banner art: a rising sun over lotus petals. */
function Banner({ w }: { w: number }) {
  return <View><Svg width={w} height={86} viewBox={`0 0 ${w} 86`}>
    <Defs><LinearGradient id="sky" x1="0" y1="0" x2="0" y2="1"><Stop offset="0" stopColor="#FFB547" /><Stop offset="1" stopColor="#FF7A59" /></LinearGradient></Defs>
    <Rect x={0} y={0} width={w} height={86} rx={20} fill="url(#sky)" />
    <Circle cx={w - 60} cy={70} r={34} fill="#FFE3A3" opacity={0.9} />
    {[-2, -1, 0, 1, 2].map(k => <Ellipse key={k} cx={w - 60 + k * 14} cy={78} rx={9} ry={20} fill="#F7B7C4" stroke="#fff" strokeWidth={1} transform={`rotate(${k * 18} ${w - 60 + k * 14} 78)`} />)}
    <SText fontFamily={svgFace() ?? 'sans-serif'} x={18} y={40} fontSize={26} fontWeight="800" fill="#fff">{$t("app.screens.MokshaPatam.moksha_patam", "Moksha Patam")}</SText>
  </Svg><View pointerEvents="none" style={{ position: 'absolute', left: 18, right: 112, top: 48 }}><Text numberOfLines={2} maxFontSizeMultiplier={1.1} style={{ fontSize: 12, lineHeight: 15, color: '#fff' }}>{$t("app.screens.MokshaPatam.climb_the_ladders_dodge_naga_reach_the_l", "Climb the ladders, dodge Naga, reach the lotus")}</Text></View></View>;
}

/** route.params.gameId = a game with people on other phones: the server rolls and moves (game_rules/mokshapatam.py). Otherwise one phone is passed round. */
export function GameSnakes({ route, navigation }: any = {}) {
  const matchId: string | undefined = route?.params?.gameId; const other: string = route?.params?.other || 'Opponent'; const myId = useSession(x => x.activeId);
  const { g, msg, busy: sending, load, send } = useMatch<SLServer>(matchId, navigation); const v = g?.state?.players ? g.state : null;
  const on = useConfig(x => gamesOn(x.cfg.features) && (x.cfg.features.game_snakeladder === true || (x.cfg.features as any).game_mokshapatam === true));   // D3: one game, one switch (game_snakeladder); the old name still counts
  const me = useSession(s => s.accounts.find(a => a.id === s.activeId)); const myName = (me as any)?.name || (me as any)?.handle || 'You';
  const [vs, setVs] = useState(false); const names = v ? v.players.map((id, i) => (id === myId ? myName : v.players.length === 2 ? other : `Player ${i + 1}`)) : [myName, vs ? 'Computer' : 'Friend'];
  const { width } = useWindowDimensions(); const size = Math.min(width - 32, 380);
  const [local, setS] = useState<SL>(() => slNew(2)); const s = useMemo(() => (v ? slFrom(v) : local), [v, local]); const seen = useRef(-1); const [shown, setShown] = useState<number[]>([0, 0]); const [die, setDie] = useState(1); const [busy, setBusy] = useState(false); const [party, setParty] = useState(false);
  const spin = useRef(new Animated.Value(0)).current; const rm = useReduceMotion(); const timers = useRef<ReturnType<typeof setTimeout>[]>([]);
  useEffect(() => () => timers.current.forEach(clearTimeout), []);
  const moDice = useMotion('glow.game_snakes_ladders_dice_roll'); const moLadder = useMotion('glow.game_snakes_ladders_ladder_up'); const moSnake = useMotion('glow.game_snakes_ladders_snake_down'); const moWin = useMotion('glow.game_snakes_ladders_reach_100'); const moHop = useMotion('glow.game_snakes_ladders_token_step'); const moTurn = useMotion('glow.game_snakes_ladders_turn_change');   // R124 (games area, OFF), hooks before the early return
  const walk = (who: number, from: number, r: number, finish: () => void) => {   // the die turns, then the token hops; with less motion both change at once
    if (rm) { setDie(r); finish(); return; }
    setBusy(true); spin.setValue(0); Animated.timing(spin, { toValue: 1, duration: DUR.wobble, easing: EASE.out, useNativeDriver: true }).start(() => setDie(r));
    const path = hopPath(from, r); const t0 = DUR.emphasis;
    path.forEach((n, i) => timers.current.push(setTimeout(() => setShown(p => { const q = [...p]; q[who] = n; return q; }), t0 + i * DUR.micro)));
    timers.current.push(setTimeout(finish, t0 + path.length * DUR.micro + (JUMPS[from + r] ? DUR.settle : 0)));
  };
  useEffect(() => {   // the server's last roll, shown on both phones
    if (!v) return; const n = v.log_n ?? 0, l = v.log?.[v.log.length - 1], one = seen.current >= 0 && n === seen.current + 1; const fresh = seen.current >= 0 && n > seen.current; seen.current = n;
    const finish = () => { setShown(s.pos); setBusy(false); if (fresh && v.result?.winner && v.result.winner === myId) setParty(true); };
    timers.current.forEach(clearTimeout); timers.current = [];
    if (one && l) walk(v.players.indexOf(l.by), l.from, l.roll, finish); else { if (l) setDie(l.roll); finish(); }
  }, [g?.version]);
  const bot = vs && !matchId && s.turn === 1 && s.winner == null; const turnOf = useRef(() => {});
  useEffect(() => { if (!on || !bot || busy) return; const h = setTimeout(() => turnOf.current(), DUR.emphasis * 2); return () => clearTimeout(h); }, [on, bot, busy, s]);
  if (!on) return <Screen><Header title={$t("app.screens.MokshaPatam.title", "Moksha Patam")} /><OffNote text={$t("app.screens.MokshaPatam.this_game_is_turned_off_by_vibeloop", "This game is turned off by LoopVib.")} of={['chatGames', 'game_snakeladder']} /></Screen>;

  if (matchId && !v) return <Screen><Header title={$t("app.screens.MokshaPatam.title", "Moksha Patam")} /><Text style={T.small}>{msg ?? (g ? 'Waiting for players.' : 'Loading…')}</Text>{msg ? <Btn small kind="ghost" title={$t("app.screens.MokshaPatam.try_again", "Try again")} onPress={load} /> : null}</Screen>;
  const mine = !matchId || (g?.status === 'open' && v?.turn === myId); const over = s.winner != null || (!!matchId && g?.status !== 'open');
  const roll = () => {
    if (busy || sending || !mine || over) return; if (matchId) { send({ roll: true }); return; }
    const r = 1 + Math.floor(Math.random() * 6); const next = slMove(s, r); const who = s.turn; const from = s.pos[who];
    walk(who, from, r, () => { setS(next); setShown(next.pos); setBusy(false); if (next.winner != null && (!vs || next.winner === 0)) setParty(true); });
  };
  turnOf.current = roll;
  const restart = () => { timers.current.forEach(clearTimeout); timers.current = []; setBusy(false); setS(slNew(2)); setShown([0, 0]); setParty(false); };
  const c = size / 10;
  const jumps = Object.entries(JUMPS).map(([a, b]) => [Number(a), b] as const);
  return <Screen><Header title={$t("app.screens.MokshaPatam.title", "Moksha Patam")} /><View testID="game-snakeladder">
    {!matchId && navigation ? <FindPlayer game="mokshapatam" navigation={navigation} /> : null}
    {matchId ? <GamePlayers other={other} route={route} /> : null}
    {matchId ? <PlayAgain g={g} other={other} navigation={navigation} route={route} /> : null}
    {matchId ? null : <GameOpponent computer={vs} onChange={x => { setVs(x); restart(); }} />}
    <Banner w={size} />
    <View testID="game-snakeladder-players" style={{ flexDirection: 'row', gap: S.sm, marginVertical: S.sm }}>
      {names.map((n, i) => <View key={i} style={{ flex: 1, flexDirection: 'row', alignItems: 'center', gap: 8, padding: S.sm, borderRadius: 14, backgroundColor: s.turn === i && s.winner == null ? skyTint('#FFF3DC') : C.surface, borderWidth: s.turn === i ? 2 : 1, borderColor: s.turn === i ? SAFFRON : C.line }}>
        <View style={{ width: 32, height: 32, borderRadius: 16, backgroundColor: TOKEN[i], alignItems: 'center', justifyContent: 'center' }}><Text style={{ color: '#fff', fontWeight: '800' }}>{n.slice(0, 1).toUpperCase()}</Text></View>
        <View style={{ flex: 1, minWidth: 0 }}><Text numberOfLines={1} style={{ fontWeight: '700', color: C.ink }}>{n}</Text><Text style={T.small}>{sayWith($t('app.screens.MokshaPatam.on', "on {x}"), shown[i] || 'start')}</Text></View></View>)}
    </View>
    <View testID="game-snakeladder-board" style={{ alignSelf: 'center', borderRadius: 16, overflow: 'hidden', borderWidth: 3, borderColor: INDIGO }}>
      <Svg width={size} height={size} viewBox={`0 0 ${size} ${size}`}>
        {Array.from({ length: 100 }, (_, i) => i + 1).map(n => { const { x, y } = cellXY(n, size); const dark = isDark(n);   // a true checkerboard by row and column on screen
          return <G key={n}><Rect x={x - c / 2} y={y - c / 2} width={c} height={c} fill={n === 100 ? '#FCE4EC' : dark ? SAFFRON : CREAM} opacity={dark ? 0.55 : 1} />
            <SText fontFamily={svgFace() ?? 'sans-serif'} x={x - c / 2 + 3} y={y - c / 2 + 10} fontSize={11} fill={INDIGO} opacity={0.7}>{n}</SText></G>; })}
        {jumps.filter(([a, b]) => b > a).map(([a, b]) => { const L = ladder(cellXY(a, size), cellXY(b, size), c * 0.42);
          return <G key={`l${a}`}>{L.rails.map((r, i) => <Line key={i} x1={r[0]} y1={r[1]} x2={r[2]} y2={r[3]} stroke="#8B5A2B" strokeWidth={3.5} strokeLinecap="round" />)}{L.rungs.map((r, i) => <Line key={`r${i}`} x1={r[0]} y1={r[1]} x2={r[2]} y2={r[3]} stroke="#B07A3F" strokeWidth={2.5} />)}</G>; })}
        {jumps.filter(([a, b]) => b < a).map(([a, b], k) => { const h = cellXY(a, size), t = cellXY(b, size); const d = snakePath(h, t, c * 0.9 * (k % 2 ? 1 : -1));
          return <G key={`s${a}`}><Path d={d} stroke={LEAF} strokeWidth={c * 0.34} strokeLinecap="round" fill="none" /><Path d={d} stroke="#9BE7A8" strokeWidth={c * 0.1} strokeDasharray="4 6" strokeLinecap="round" fill="none" />
            <Circle cx={h.x} cy={h.y} r={c * 0.26} fill={LEAF} /><Circle cx={h.x - c * 0.09} cy={h.y - c * 0.06} r={2.2} fill="#fff" /><Circle cx={h.x + c * 0.09} cy={h.y - c * 0.06} r={2.2} fill="#fff" /><Path d={`M${h.x},${h.y + c * 0.2} l0,${c * 0.16} m0,0 l-3,4 m3,-4 l3,4`} stroke={TERRA} strokeWidth={1.5} /></G>; })}
        {(() => { const { x, y } = cellXY(100, size); return [0, 1, 2, 3, 4, 5].map(k => <Ellipse key={k} cx={x} cy={y} rx={c * 0.14} ry={c * 0.34} fill="#F48FB1" opacity={0.85} transform={`rotate(${k * 30} ${x} ${y})`} />); })()}
        {shown.map((p, i) => { if (!p) return null; const { x, y } = cellXY(p, size); const off = (i - 0.5) * c * 0.3;
          return <G key={`t${i}`}><Circle cx={x + off} cy={y + 3} r={c * 0.27} fill="#0003" /><Circle cx={x + off} cy={y} r={c * 0.27} fill={TOKEN[i]} stroke="#fff" strokeWidth={2} /><SText fontFamily={svgFace() ?? 'sans-serif'} x={x + off} y={y + 4} fontSize={11} fontWeight="800" fill="#fff" textAnchor="middle">{names[i].slice(0, 1).toUpperCase()}</SText></G>; })}
      </Svg>
    </View>
    <View style={{ flexDirection: 'row', alignItems: 'center', justifyContent: 'center', gap: S.lg, marginTop: S.md }}>
      <Pressable accessibilityRole="button" accessibilityLabel={$t("app.screens.MokshaPatam.roll_the_die", "Roll the die")} onPress={roll} disabled={busy || sending || !mine || bot || over}><Die n={die} spin={spin} /></Pressable>
      <View style={{ minWidth: 0, flexShrink: 1 }}>
        <Text style={{ fontWeight: '800', color: C.ink, fontSize: 16 }}>{s.winner != null && !busy ? `${names[s.winner]} reached the lotus!` : busy ? 'Moving…' : over ? 'This game is over.' : mine && !bot ? `${names[s.turn]}, tap the die` : `Waiting for ${names[s.turn]}`}</Text>
        <Fx on={moHop && busy} kind="pop" changesOnly trigger={busy}><Fx on={moTurn} kind="slide" changesOnly trigger={s.turn}><Fx on={moDice} kind="pop" changesOnly trigger={s.last}><Fx on={moLadder && !!s.last && s.last.to > s.last.from + s.last.roll} kind="rise" changesOnly trigger={s.last}><Fx on={moSnake && !!s.last && s.last.to < s.last.from + s.last.roll} kind="wobble" changesOnly trigger={s.last}><Fx on={moWin && s.winner != null} kind="rise" changesOnly trigger={s.winner}><Text style={T.small}>{s.last ? `Rolled ${s.last.roll}: ${s.last.from || 'start'} → ${s.last.to}${JUMPS[s.last.from + s.last.roll] ? (s.last.to > s.last.from + s.last.roll ? ' · up a ladder' : ' · Naga bit!') : ''}` : 'Exactly 100 wins. A 6 rolls again.'}</Text></Fx></Fx></Fx></Fx></Fx></Fx>
      </View>
    </View>
    {msg ? <Text accessibilityRole="alert" style={[T.small, { textAlign: 'center', color: C.danger, marginTop: S.sm }]}>{msg}</Text> : null}
    {s.winner != null && !matchId ? <Btn kind="ghost" title={$t("app.screens.MokshaPatam.play_again", "Play again")} onPress={restart} style={{ marginTop: S.md }} /> : null}
    <GameSound cues={[['dice', busy ? 1 : 0], ['win', party ? 1 : 0]]} />
    <Celebrate show={party} onDone={() => setParty(false)} />
  </View></Screen>;
}
