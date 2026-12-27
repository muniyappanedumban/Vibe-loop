import { skyTint } from '../../theme/skylineTheme';
import { Ev } from '../../lib/motionEvent';
import { OffNote } from '../../components/OffNote';
// R77 first playable: Carrom, drawn in code (wooden board, corner pockets with nets, base lines, centre rose; real physics from lib/games16/carrom).
// Pass-the-phone for 2. Place the striker, aim, set power, shoot. Reduce Motion: the shot is worked out at once. Switch: chatGames AND game_carrom (OFF).
import { Icon } from '../../components/Icon';
import { t as $t } from '../../lib/config';
import React, { useEffect, useRef, useState } from 'react';
import { View, Text, Pressable, useWindowDimensions, PanResponder } from 'react-native';
import Svg, { Rect, Circle, G, Line, Path, Defs, RadialGradient, LinearGradient, Stop } from 'react-native-svg';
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
import { useMatch } from '../../lib/useMatch';
import { carromFrom, replay, POCKETS, type CarromServer, carromNew, carromBest, placeStriker, moveStriker, shoot, step, settle, moving, playOut, BASE, WALL, POCKET, type Carrom, type Disc } from '../../lib/games16/carrom';

const WOOD = '#E9C48A', WOOD2 = '#D9A75F', FRAME = '#6B3E1F';
const FILL: Record<Disc['kind'], string> = { white: '#FFF8EC', black: '#2B2B2B', queen: '#D7263D', striker: '#3E63DD' };

/** route.params.gameId = a game with somebody on another phone: the server plays each shot (game_rules/carrom.py). Otherwise one phone is passed round. */
export function GameCarrom({ route, navigation }: any = {}) {
  const matchId: string | undefined = route?.params?.gameId; const other: string = route?.params?.other || 'Opponent'; const myId = useSession(x => x.activeId);
  const { g, msg, busy: sending, load, send } = useMatch<CarromServer>(matchId, navigation); const v = g?.state?.discs ? g.state : null;
  const on = useConfig(x => gamesOn(x.cfg.features) && x.cfg.features.game_carrom === true);
  const me = useSession(s => s.accounts.find(a => a.id === s.activeId)); const myName = (me as any)?.name || 'You'; const [vs, setVs] = useState(false); const ease = useComputer('carrom', on && vs && !matchId); const names = v ? v.players.map(id => (id === myId ? myName : other)) : [myName, vs ? 'Computer' : 'Friend'];
  const turned = !!v && v.players[1] === myId; const flip = useRef(1); flip.current = turned ? -1 : 1;   // my own line is always at the bottom
  const { width } = useWindowDimensions(); const size = Math.min(width - 32, 380);
  const [s, setS] = useState<Carrom>(carromNew); const [angle, setAngle] = useState(-Math.PI / 2); const [power, setPower] = useState(0.6); const [party, setParty] = useState(false);
  const rm = useReduceMotion(); const raf = useRef<number | null>(null); const fell = useRef<Disc[]>([]); const cur = useRef(s); cur.current = s;
  useEffect(() => () => { if (raf.current != null) cancelAnimationFrame(raf.current); }, []);
  useEffect(() => { setAngle(s.turn ? Math.PI / 2 : -Math.PI / 2); }, [s.turn]);   // each player aims away from their own line
  const striker = s.discs.find(d => d.kind === 'striker')!; const busy = moving(s);
  const pan = useRef(PanResponder.create({ onStartShouldSetPanResponder: () => !moving(cur.current), onMoveShouldSetPanResponder: () => !moving(cur.current),
    onPanResponderMove: (_e, g) => { const st = cur.current.discs.find(d => d.kind === 'striker')!; const tx = st.x * size - g.dx * flip.current, ty = st.y * size - g.dy * flip.current;   // pull back like a sling: aim is opposite the drag
      const a = Math.atan2(ty - st.y * size, tx - st.x * size); if (Number.isFinite(a) && Math.hypot(g.dx, g.dy) > 8) { setAngle(a); setPower(Math.min(1, Math.hypot(g.dx, g.dy) / (size * 0.35))); } } })).current;
  const moPocket = useMotion('glow.game_carrom_coin_pocket'); const moQueen = useMotion('glow.game_carrom_queen_cover'); const moFoul = useMotion('glow.game_carrom_foul'); const moTurn = useMotion('glow.game_carrom_turn_change'); const moWin = useMotion('glow.game_carrom_win');   // R124 game motions (games area, OFF), hooks before the early return
  const run = (from: Carrom, done: (st: Carrom) => void) => {   // the shot, drawn until everything has stopped
    fell.current = []; let last = Date.now(), over = 0; let st = from; setS(st); const H = 1 / 120;
    const tick = () => { const now = Date.now(); over += Math.min(0.05, (now - last) / 1000); last = now;
      while (over >= H && moving(st)) { const r = step(st, H); st = r.s; fell.current.push(...r.fell); over -= H; }
      if (moving(st)) { setS(st); raf.current = requestAnimationFrame(tick); } else { raf.current = null; done(st); } };
    raf.current = requestAnimationFrame(tick);
  };
  const was = useRef<Carrom | null>(null); const seen = useRef(-1);
  useEffect(() => {   // the server's last shot, shown on both phones, then the board as the server has it
    if (!v) return; const n = v.log_n ?? 0, l = v.log?.[v.log.length - 1], now = carromFrom(v), before = was.current, one = seen.current >= 0 && n === seen.current + 1; const fresh = seen.current >= 0 && n > seen.current; seen.current = n; was.current = now;
    if (raf.current != null) { cancelAnimationFrame(raf.current); raf.current = null; }
    const end = () => { setS(now); if (fresh && v.result?.winner && v.result.winner === myId) setParty(true); };
    if (one && l && before && !rm) run(replay(before, v.players.indexOf(l.by) as 0 | 1, l), end); else end();
  }, [g?.version]);
  const bot = vs && !matchId && s.turn === 1 && s.winner == null; const turnOf = useRef(async (_live: () => boolean) => {});   // the computer plays black
  useEffect(() => { if (!on || !bot || busy) return; let live = true; const h = setTimeout(() => { void turnOf.current(() => live); }, 600); return () => { live = false; clearTimeout(h); }; }, [on, bot, busy, s]);
  if (!on) return <Screen><Header title={$t("app.screens.games16.Carrom.title", "Carrom")} /><OffNote text={$t("app.screens.games16.Carrom.this_game_is_turned_off_by_vibeloop", "This game is turned off by LoopVib.")} of={['chatGames', 'game_carrom']} /></Screen>;
  if (matchId && !v) return <Screen><Header title={$t("app.screens.games16.Carrom.title", "Carrom")} /><Text style={T.small}>{msg ?? (g?.state?.players ? $t("app.screens.games16.Carrom.older_version", "This game began on an older version. Please start a new one.") : g ? 'Waiting for the other player.' : 'Loading…')}</Text>{msg ? <Btn small kind="ghost" title={$t("app.screens.games16.Carrom.try_again", "Try again")} onPress={load} /> : null}</Screen>;
  const mine = !matchId || (g?.status === 'open' && v?.turn === myId && !sending); const over = s.winner != null || (!!matchId && g?.status !== 'open');
  const fire = () => {
    const shot = shoot(s, angle, power); if (shot === s) return;
    if (matchId) { if (mine) send({ x: striker.x, angle, power }); return; }
    play(shot);
  };
  const play = (shot: Carrom) => {
    const done = (end: Carrom) => { setS(end); if (end.winner != null && (!vs || end.winner === 0)) setParty(true); };
    if (rm) done(playOut(shot)); else run(shot, st => done(settle(st, fell.current)));
  };
  turnOf.current = async live => { const b = await carromBest(s, () => new Promise(r => setTimeout(() => r(live()), 0))); if (b && live()) play(shoot(placeStriker(s, b.x), b.angle + (Math.random() - 0.5) * (0.02 + 0.05 * ease.current), b.power)); };   // a hand that shakes a little, like anybody's
  const restart = () => { if (raf.current != null) cancelAnimationFrame(raf.current); raf.current = null; setS(carromNew()); setParty(false); };
  const L = size; const aimLen = 0.12 + power * 0.25;
  return <Screen><Header title={$t("app.screens.games16.Carrom.title", "Carrom")} /><View testID="game-carrom">
    {!matchId && navigation ? <FindPlayer game="carrom" navigation={navigation} /> : null}
    {matchId ? <GamePlayers other={other} route={route} /> : null}
    {matchId ? <PlayAgain g={g} other={other} navigation={navigation} route={route} /> : null}
    <GameRound game="carrom" />
    <View style={{ flexDirection: 'row', gap: S.sm, marginBottom: S.sm }}>{names.map((n, i) => <View key={i} style={{ flex: 1, padding: S.sm, borderRadius: 14, borderWidth: s.turn === i ? 2 : 1, borderColor: s.turn === i ? '#D9A75F' : C.line, backgroundColor: s.turn === i ? skyTint('#FFF3DC') : C.surface, flexDirection: 'row', alignItems: 'center', gap: 8 }}>
      <View style={{ width: 26, height: 26, borderRadius: 13, backgroundColor: FILL[i ? 'black' : 'white'], borderWidth: 2, borderColor: '#999' }} /><View style={{ flex: 1, minWidth: 0 }}><Text accessibilityLabel={s.queenBy === i ? `${n}, has the queen` : n} numberOfLines={1} style={{ fontWeight: '700', color: C.ink }}>{n}</Text><Text style={T.small}>{s.score[i]} {$t("app.screens.games16.Carrom.of_9", "of 9")}{s.queenBy === i ? <> · <Icon name="star" size={12} color="#B7791F" /></> : null}</Text></View></View>)}</View>
    {matchId ? null : <GameOpponent computer={vs} onChange={x => { setVs(x); restart(); }} />}
    <View testID="game-carrom-board" style={{ alignSelf: 'center', borderRadius: 18, overflow: 'hidden', transform: [{ rotate: turned ? '180deg' : '0deg' }] }} {...pan.panHandlers}>
      <Svg width={L} height={L} viewBox="0 0 1 1">
        <Defs><RadialGradient id="wd" cx="0.5" cy="0.5" r="0.7"><Stop offset="0" stopColor={WOOD} /><Stop offset="1" stopColor={WOOD2} /></RadialGradient>
          <LinearGradient id="fr" x1="0" y1="0" x2="1" y2="1"><Stop offset="0" stopColor="#8A5530" /><Stop offset="1" stopColor={FRAME} /></LinearGradient></Defs>
        <Rect width={1} height={1} fill="url(#fr)" /><Rect x={WALL} y={WALL} width={1 - 2 * WALL} height={1 - 2 * WALL} fill="url(#wd)" />
        {POCKETS.map(([x, y], i) => <G key={i}><Circle cx={x} cy={y} r={POCKET} fill="#1B1B1B" /><Circle cx={x} cy={y} r={POCKET * 0.7} fill="none" stroke="#444" strokeWidth={0.004} strokeDasharray="0.01 0.008" /></G>)}
        {[BASE[0], BASE[1]].map((y, i) => <G key={`b${i}`}><Line x1={0.2} y1={y - 0.035} x2={0.8} y2={y - 0.035} stroke="#7A4A22" strokeWidth={0.004} /><Line x1={0.2} y1={y + 0.035} x2={0.8} y2={y + 0.035} stroke="#7A4A22" strokeWidth={0.004} />
          <Circle cx={0.2} cy={y} r={0.035} fill="#C0392B" opacity={0.85} /><Circle cx={0.8} cy={y} r={0.035} fill="#C0392B" opacity={0.85} /></G>)}
        {[0.14, 0.86].map((x, i) => <G key={`s${i}`}><Line x1={x - 0.035} y1={0.2} x2={x - 0.035} y2={0.8} stroke="#7A4A22" strokeWidth={0.004} /><Line x1={x + 0.035} y1={0.2} x2={x + 0.035} y2={0.8} stroke="#7A4A22" strokeWidth={0.004} /></G>)}
        <Circle cx={0.5} cy={0.5} r={0.16} fill="none" stroke="#7A4A22" strokeWidth={0.004} /><Circle cx={0.5} cy={0.5} r={0.04} fill="none" stroke="#C0392B" strokeWidth={0.005} />
        {Array.from({ length: 8 }, (_, i) => { const a = (Math.PI / 4) * i; return <Path key={`p${i}`} d={`M0.5,0.5 Q${0.5 + Math.cos(a + 0.3) * 0.08},${0.5 + Math.sin(a + 0.3) * 0.08} ${0.5 + Math.cos(a) * 0.15},${0.5 + Math.sin(a) * 0.15} Q${0.5 + Math.cos(a - 0.3) * 0.08},${0.5 + Math.sin(a - 0.3) * 0.08} 0.5,0.5`} fill="#C0392B" opacity={0.18} />; })}
        {!busy && !over && mine && !bot ? <Line x1={striker.x} y1={striker.y} x2={striker.x + Math.cos(angle) * aimLen} y2={striker.y + Math.sin(angle) * aimLen} stroke="#fff" strokeWidth={0.006} strokeDasharray="0.015 0.01" /> : null}
        {s.discs.filter(d => !d.in).map(d => <G key={d.id}><Circle cx={d.x + 0.004} cy={d.y + 0.006} r={d.r} fill="#0004" /><Circle cx={d.x} cy={d.y} r={d.r} fill={FILL[d.kind]} stroke={d.kind === 'white' ? '#C9B48F' : '#0006'} strokeWidth={0.003} />
          <Circle cx={d.x} cy={d.y} r={d.r * 0.62} fill="none" stroke={d.kind === 'black' ? '#555' : d.kind === 'white' ? '#D8C39C' : '#ffffff88'} strokeWidth={0.003} />{d.kind === 'striker' ? <Circle cx={d.x} cy={d.y} r={d.r * 0.25} fill="#fff" opacity={0.8} /> : null}</G>)}
      </Svg>
    </View>
    <Fx on={moPocket} kind="pop" changesOnly trigger={s.score[0] + s.score[1]}><Fx on={moQueen && s.queenBy != null} kind="stamp" changesOnly trigger={s.queenBy}><Fx on={moFoul} kind="wobble" changesOnly trigger={s.fouls[0] + s.fouls[1]}><Fx on={moTurn} kind="slide" changesOnly trigger={s.turn}><Fx on={moWin && s.winner != null} kind="rise" changesOnly trigger={s.winner}><Text style={[T.small, { textAlign: 'center', marginTop: 6 }]}>{s.winner != null ? `${names[s.winner]} wins!` : busy ? '…' : over ? 'This game is over.' : !mine || bot ? `${s.msg ? `${s.msg} ` : ''}Waiting for ${names[s.turn]}.` : s.msg || `${names[s.turn]}: drag back from the board to aim, or use the buttons.`}</Text></Fx></Fx></Fx></Fx></Fx>
    {!busy && !over && mine && !bot ? <>
      <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 6, justifyContent: 'center', marginTop: S.sm }}>
        <Chip label={$t("app.screens.games16.Carrom.move_left", "Move left")} onPress={() => setS(moveStriker(s, flip.current > 0 ? -1 : 1))} /><Chip label={$t("app.screens.games16.Carrom.move", "Move right")} onPress={() => setS(moveStriker(s, flip.current > 0 ? 1 : -1))} />
        <Chip label="↺ Aim" onPress={() => setAngle(a => a - 0.08)} /><Chip label={$t("app.screens.games16.Carrom.aim", "Aim ↻")} onPress={() => setAngle(a => a + 0.08)} />
      </View>
      <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 6, justifyContent: 'center', marginTop: S.sm }}>{[0.3, 0.6, 0.9].map(p => <Chip key={p} label={p < 0.5 ? 'Soft' : p < 0.8 ? 'Medium' : 'Hard'} active={Math.abs(power - p) < 0.15} onPress={() => setPower(p)} />)}</View>
      <Btn title={$t("app.screens.games16.Carrom.shoot", "Shoot")} onPress={fire} style={{ marginTop: S.sm }} />
    </> : null}
    {msg ? <Text accessibilityRole="alert" style={[T.small, { textAlign: 'center', color: C.danger, marginTop: S.sm }]}>{msg}</Text> : null}
    {s.winner != null && !matchId ? <Ev motionKey="glow.game_shared_rematch" kind="rise"><Btn kind="ghost" title={$t("app.screens.games16.Carrom.play_again", "Play again")} onPress={restart} style={{ marginTop: S.md }} /></Ev> : null}
    <GameSound cues={[['point', s.score[0] + s.score[1]], ['out', s.fouls[0] + s.fouls[1]], ['win', party ? 1 : 0]]} />
    <Celebrate show={party} onDone={() => setParty(false)} />
  </View></Screen>;
}
