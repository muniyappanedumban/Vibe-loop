import { svgFace } from '../../theme/skylineFonts';
import { Ev } from '../../lib/motionEvent';
import { OffNote } from '../../components/OffNote';
// R77 first playable: Ludo, drawn in code (R75 style). Pass-the-phone for 2 or 4; real name on your colour. Switch: chatGames AND game_ludo (OFF).
import { t as $t } from '../../lib/config';
import React, { useEffect, useRef, useState } from 'react';
import { View, Text, Pressable, Animated, useWindowDimensions } from 'react-native';
import Svg, { Rect, Circle, G, Path, Polygon, Text as SText, Defs, LinearGradient, Stop } from 'react-native-svg';
import { Screen, Header, Btn, Chip } from '../../components/UI';
import { FindPlayer } from '../../components/FindPlayer';
import { GamePlayers } from '../../components/GamePlayers';
import { GameSound } from '../../components/GameSound';
import { PlayAgain } from '../../components/PlayAgain';
import { GameRound } from '../../components/GameRound';
import { useComputer } from '../../lib/useComputer';
import { GameOpponent } from '../../components/GameOpponent';
import { C, T, S } from '../../theme/tokens';
import { useConfig } from '../../lib/config';
import { useSession } from '../../lib/api';
import { gamesOn } from '../../lib/games';
import { useReduceMotion, Celebrate, Fx, useMotion } from '../../lib/motion';
import { DUR, EASE } from '../../theme/motionTokens';
import { useMatch } from '../../lib/useMatch';
import { ludoFrom, ludoLast, type LudoServer, ludoNew, ludoRoll, ludoMove, ludoEvents, ludoBest, movable, cellOf, ringCells, laneCells, SAFE, type Ludo } from '../../lib/games16/ludo';
import { Die } from '../MokshaPatam';

const COL = ['#E5484D', '#30A46C', '#F5B400', '#3E63DD'];          // our palette: red, green, gold, blue
const SOFT = ['#FDECEC', '#E6F6EC', '#FFF6D6', '#E8EEFD'];
const NAME = ['Red', 'Green', 'Gold', 'Blue'];

function Star({ x, y, r }: { x: number; y: number; r: number }) {
  const pts = Array.from({ length: 10 }, (_, i) => { const a = (Math.PI / 5) * i - Math.PI / 2; const rr = i % 2 ? r * 0.45 : r; return `${(x + Math.cos(a) * rr).toFixed(1)},${(y + Math.sin(a) * rr).toFixed(1)}`; }).join(' ');
  return <Polygon points={pts} fill="#fff" opacity={0.9} stroke="#0002" strokeWidth={0.5} />;
}

/** route.params.gameId = a game with people on other phones: the server rolls and checks (game_rules/ludo.py). Otherwise one phone is passed round. */
export function GameLudo({ route, navigation }: any = {}) {
  const matchId: string | undefined = route?.params?.gameId; const other: string = route?.params?.other || 'Opponent'; const myId = useSession(x => x.activeId);
  const { g, msg, busy: sending, load, send } = useMatch<LudoServer>(matchId, navigation); const v = g?.state?.players ? g.state : null;
  const on = useConfig(x => gamesOn(x.cfg.features) && x.cfg.features.game_ludo === true);
  const me = useSession(s => s.accounts.find(a => a.id === s.activeId)); const myName = (me as any)?.name || 'You';
  const { width } = useWindowDimensions(); const size = Math.min(width - 32, 380); const u = size / 15;
  const [four, setFour] = useState(false); const [local, setS] = useState<Ludo>(() => ludoNew([0, 2])); const s = v ? ludoFrom(v) : local; const [die, setDie] = useState(1); const [party, setParty] = useState(false); const [busy, setBusy] = useState(false);
  const spin = useRef(new Animated.Value(0)).current; const rm = useReduceMotion(); const tm = useRef<ReturnType<typeof setTimeout> | null>(null);
  useEffect(() => () => { if (tm.current) clearTimeout(tm.current); }, []);
  const moDice = useMotion('glow.game_ludo_dice_roll'); const moStep = useMotion('glow.game_ludo_token_step'); const moWin = useMotion('glow.game_ludo_win'); const moOut = useMotion('glow.game_ludo_token_out'); const moCap = useMotion('glow.game_ludo_capture'); const moHome = useMotion('glow.game_ludo_home_run'); const [ev, setEv] = useState({ out: 0, cap: 0, home: 0 }); const [moves, setMoves] = useState(0); const [rolls, setRolls] = useState(0); const seen = useRef(-1);   // R124 game motions (games area, OFF), hooks before the early return
  useEffect(() => {   // what the server says was rolled and moved: the die and the motions, on both phones
    if (!v) return; const l = v.log?.[v.log.length - 1]; const r = v.pending ?? v.rolls?.[v.rolls.length - 1]; if (r) setDie(r); setRolls(v.rolls_n ?? 0);
    if (l?.to && (v.log_n ?? 0) > seen.current) { setMoves(v.log_n ?? 0); if (seen.current >= 0) setEv(x => ({ out: x.out + (l.to === 1 ? 1 : 0), cap: x.cap + (l.captured?.length ? 1 : 0), home: x.home + (l.to === 57 ? 1 : 0) })); }
    if (seen.current >= 0 && v.result?.winner && v.result.winner === myId && (v.log_n ?? 0) > seen.current) setParty(true);
    seen.current = v.log_n ?? 0;
  }, [g?.version]);
  const [vs, setVs] = useState(false); const ease = useComputer('ludo', on && vs && !matchId); const bot = vs && !matchId && s.turn > 0 && s.winner == null; const turnOf = useRef(() => {});   // against the computer, every colour but mine is played by it
  useEffect(() => { if (!on || !bot || busy) return; const h = setTimeout(() => turnOf.current(), DUR.emphasis * 2); return () => clearTimeout(h); }, [on, bot, busy, s]);
  if (!on) return <Screen><Header title={$t("app.screens.games16.Ludo.title", "Ludo")} /><OffNote text={$t("app.screens.games16.Ludo.this_game_is_turned_off_by_vibeloop", "This game is turned off by LoopVib.")} of={['chatGames', 'game_ludo']} /></Screen>;
  if (matchId && !v) return <Screen><Header title={$t("app.screens.games16.Ludo.title", "Ludo")} /><Text style={T.small}>{msg ?? (g ? 'Waiting for players.' : 'Loading…')}</Text>{msg ? <Btn small kind="ghost" title={$t("app.screens.games16.Ludo.try_again", "Try again")} onPress={load} /> : null}</Screen>;
  const nameOf = (id: string) => (id === myId ? myName : v && v.players.length === 2 ? other : `${NAME[v?.players.indexOf(id) ?? 0] ?? ''} player`);
  const names = (c: number) => (v ? nameOf(v.players[c]) : c === s.players[0] ? myName : vs ? (s.players.length === 2 ? 'Computer' : `${NAME[c]} computer`) : `${NAME[c]} player`); const mine = !matchId || (g?.status === 'open' && v?.turn === myId); const over = s.winner != null || (!!matchId && g?.status !== 'open');
  const colour = s.players[s.turn]; const can = mine && !bot && !sending && s.roll != null ? movable(s, s.roll) : [];
  const roll = () => {
    if (busy || sending || !mine || s.roll != null || over) return;
    if (matchId) { if (!rm) { spin.setValue(0); Animated.timing(spin, { toValue: 1, duration: DUR.wobble, easing: EASE.out, useNativeDriver: true }).start(); } send({ roll: true }); return; }
    const r = 1 + Math.floor(Math.random() * 6);
    const apply = () => { setDie(r); const n = ludoRoll(s, r); setS(n); setRolls(x => x + 1); setBusy(false); };
    if (rm) return apply();
    setBusy(true); spin.setValue(0); Animated.timing(spin, { toValue: 1, duration: DUR.wobble, easing: EASE.out, useNativeDriver: true }).start(); tm.current = setTimeout(apply, DUR.wobble);
  };
  const move = (i: number) => { if (matchId) { send({ token: i }); return; } const n = ludoMove(s, i); const e = ludoEvents(s, n, i); setEv(v => ({ out: v.out + e.out, cap: v.cap + e.cap, home: v.home + e.home })); setS(n); setMoves(m => m + 1); if (n.winner != null && (!vs || n.winner === s.players[0])) setParty(true); };
  turnOf.current = () => { if (s.roll == null) roll(); else { const i = ludoBest(s, ease.current); if (i != null) move(i); } };
  const restart = (f: boolean) => { if (tm.current) clearTimeout(tm.current); setBusy(false); setFour(f); setS(ludoNew(f ? [0, 1, 2, 3] : [0, 2])); setParty(false); };
  const sq = (x: number, y: number, fill: string, k: string) => <Rect key={k} x={x * u} y={y * u} width={u} height={u} fill={fill} stroke="#0001" strokeWidth={0.6} />;
  return <Screen><Header title={$t("app.screens.games16.Ludo.title", "Ludo")} /><View testID="game-ludo">
    {!matchId && navigation ? <FindPlayer game="ludo" navigation={navigation} /> : null}
    {matchId ? <GamePlayers other={other} route={route} /> : null}
    {matchId ? <PlayAgain g={g} other={other} navigation={navigation} route={route} /> : null}
    <GameRound game="ludo" />
    <View style={{ borderRadius: 20, overflow: 'hidden', marginBottom: S.sm }}>
      <Svg width={size} height={72} viewBox={`0 0 ${size} 72`}><Defs><LinearGradient id="lb" x1="0" y1="0" x2="1" y2="0"><Stop offset="0" stopColor="#3E63DD" /><Stop offset="1" stopColor="#B05CE0" /></LinearGradient></Defs>
        <Rect width={size} height={72} fill="url(#lb)" />{COL.map((c, i) => <Circle key={i} cx={size - 110 + i * 26} cy={36} r={10} fill={c} stroke="#fff" strokeWidth={2} />)}
        <SText fontFamily={svgFace() ?? 'sans-serif'} x={16} y={34} fontSize={24} fontWeight="800" fill="#fff">{$t("app.screens.games16.Ludo.ludo", "Ludo")}</SText><SText fontFamily={svgFace() ?? 'sans-serif'} x={16} y={54} fontSize={12} fill="#fff">{$t("app.screens.games16.Ludo.race_all_four_home", "Race all four home")}</SText></Svg>
    </View>
    {matchId ? null : <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 6, marginBottom: S.sm }}><Chip label="2 players" active={!four} onPress={() => restart(false)} /><Chip label="4 players" active={four} onPress={() => restart(true)} /></View>}
    {matchId ? null : <GameOpponent computer={vs} onChange={x => { setVs(x); restart(four); }} />}
    <View testID="game-ludo-board" style={{ alignSelf: 'center', borderRadius: 14, overflow: 'hidden', borderWidth: 3, borderColor: '#2B2D6E' }}>
      <Svg width={size} height={size} viewBox={`0 0 ${size} ${size}`}>
        <Rect width={size} height={size} fill="#FFFDF7" />
        {[[0, 0], [9, 0], [9, 9], [0, 9]].map(([x, y], c) => <G key={`y${c}`}><Rect x={x * u} y={y * u} width={6 * u} height={6 * u} fill={COL[c]} /><Rect x={(x + 1) * u} y={(y + 1) * u} width={4 * u} height={4 * u} rx={u} fill="#fff" />
          {[0, 1, 2, 3].map(i => <Circle key={i} cx={(x + 2 + (i % 2) * 2) * u} cy={(y + 2 + (i < 2 ? 0 : 2)) * u} r={u * 0.6} fill={SOFT[c]} stroke={COL[c]} strokeWidth={1.5} />)}</G>)}
        {ringCells().map(([x, y], i) => sq(x, y, i % 13 === 0 ? COL[i / 13] : '#fff', `r${i}`))}
        {[0, 1, 2, 3].map(c => laneCells(c).map(([x, y], i) => sq(x, y, COL[c], `l${c}${i}`)))}
        {ringCells().map(([x, y], i) => (SAFE.has(i) && i % 13 ? <Star key={`s${i}`} x={(x + 0.5) * u} y={(y + 0.5) * u} r={u * 0.36} /> : null))}
        {[0, 1, 2, 3].map(c => { const cx = 7.5 * u, cy = 7.5 * u; const pts = [[6, 6], [9, 6], [9, 9], [6, 9]]; const a = pts[c], b = pts[(c + 1) % 4];
          return <Path key={`h${c}`} d={`M${cx},${cy} L${a[0] * u},${a[1] * u} L${b[0] * u},${b[1] * u} Z`} fill={COL[[0, 1, 2, 3][c === 0 ? 1 : c === 1 ? 2 : c === 2 ? 3 : 0]]} opacity={0.9} />; })}
        {s.players.map(c => s.pos[c].map((p, i) => { const [x, y] = cellOf(c, p, i); const live = c === colour && can.includes(i);
          return <G key={`p${c}${i}`} onPress={live ? () => move(i) : undefined}><Circle cx={(x + 0.5) * u} cy={(y + 0.5) * u + 2} r={u * 0.36} fill="#0003" />
            <Circle cx={(x + 0.5) * u} cy={(y + 0.5) * u} r={u * 0.36} fill={COL[c]} stroke={live ? '#111' : '#fff'} strokeWidth={live ? 3 : 2} /><Circle cx={(x + 0.5) * u} cy={(y + 0.5) * u - u * 0.08} r={u * 0.12} fill="#fff" opacity={0.75} /></G>; }))}
      </Svg>
      {can.length ? <View style={{ position: 'absolute', inset: 0 }} pointerEvents="box-none">{can.map(i => { const [x, y] = cellOf(colour, s.pos[colour][i], i);
        return <Pressable key={i} accessibilityRole="button" accessibilityLabel={`Move ${NAME[colour]} piece ${i + 1}`} onPress={() => move(i)} style={{ position: 'absolute', left: x * u - 4, top: y * u - 4, width: u + 8, height: u + 8, borderRadius: u }} />; })}</View> : null}
    </View>
    <View style={{ flexDirection: 'row', alignItems: 'center', justifyContent: 'center', gap: S.lg, marginTop: S.md }}>
      <Pressable accessibilityRole="button" accessibilityLabel={$t("app.screens.games16.Ludo.roll_the_die", "Roll the die")} onPress={roll} disabled={busy || sending || !mine || bot || s.roll != null || over}><Die n={die} spin={spin} /></Pressable>
      <View style={{ flexShrink: 1, minWidth: 0 }}>
        <View style={{ flexDirection: 'row', alignItems: 'center', gap: 6 }}><View style={{ width: 14, height: 14, borderRadius: 7, backgroundColor: COL[colour] }} /><Text style={{ flexShrink: 1, fontWeight: '800', fontSize: 16, color: C.ink }} numberOfLines={1} adjustsFontSizeToFit minimumFontScale={0.75}>{s.winner != null ? `${names(s.winner)} wins!` : names(colour)}</Text></View>
        <Fx on={moOut} kind="rise" changesOnly trigger={ev.out}><Fx on={moCap} kind="wobble" changesOnly trigger={ev.cap}><Fx on={moHome} kind="stamp" changesOnly trigger={ev.home}><Fx on={moDice} kind="pop" changesOnly trigger={rolls}><Fx on={moStep} kind="slide" changesOnly trigger={moves}><Fx on={moWin && s.winner != null} kind="rise" changesOnly trigger={s.winner}><Text style={T.small}>{s.winner != null ? 'All four pieces home.' : over ? 'This game is over.' : !mine || bot ? `Waiting for ${names(colour)}.` : s.roll != null ? `Rolled ${s.roll} · tap a glowing piece` : 'Tap the die. A 6 brings a piece out.'}</Text></Fx></Fx></Fx></Fx></Fx></Fx>
      </View>
    </View>
    {v && !over && ludoLast(v, nameOf) ? <Text style={[T.small, { textAlign: 'center', marginTop: S.sm }]}>{ludoLast(v, nameOf)}</Text> : null}
    {msg ? <Text accessibilityRole="alert" style={[T.small, { textAlign: 'center', color: C.danger, marginTop: S.sm }]}>{msg}</Text> : null}
    {s.winner != null && !matchId ? <Ev motionKey="glow.game_shared_rematch" kind="rise"><Btn kind="ghost" title={$t("app.screens.games16.Ludo.play_again", "Play again")} onPress={() => restart(four)} style={{ marginTop: S.md }} /></Ev> : null}
    <GameSound cues={[['dice', rolls], ['move', moves], ['hit', ev.cap], ['point', ev.home], ['win', party ? 1 : 0]]} />
    <Celebrate show={party} onDone={() => setParty(false)} />
  </View></Screen>;
}
