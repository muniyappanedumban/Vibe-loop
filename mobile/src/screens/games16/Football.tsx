import { svgFace } from '../../theme/skylineFonts';
import { skyTint } from '../../theme/skylineTheme';
import { OffNote } from '../../components/OffNote';
// R77/R79 first playable: Football penalty shoot-out, behind-the-shooter 2.5D view drawn in code (floodlit stadium, goal with net, the keeper,
// the ball on the spot). Tap where to shoot, then stop the power meter. The keeper is the computer at the hardest setting; no difficulty UI.
// Two players take turns against the keeper (5 each, then sudden death). Reduce Motion: the result shows at once. Switch: chatGames AND game_football (OFF).
import { Icon } from '../../components/Icon';
import { t as $t } from '../../lib/config';
import React, { useEffect, useRef, useState } from 'react';
import { View, Text, Pressable, useWindowDimensions } from 'react-native';
import Svg, { Rect, Circle, G, Line, Path, Ellipse, Defs, LinearGradient, RadialGradient, Stop, Text as SText } from 'react-native-svg';
import { Screen, Header, Btn } from '../../components/UI';
import { FindPlayer } from '../../components/FindPlayer';
import { GamePlayers } from '../../components/GamePlayers';
import { GameSound } from '../../components/GameSound';
import { PlayAgain } from '../../components/PlayAgain';
import { GameRound } from '../../components/GameRound';
import { C, T, S } from '../../theme/tokens';
import { useConfig } from '../../lib/config';
import { useSession } from '../../lib/api';
import { gamesOn } from '../../lib/games';
import { useReduceMotion, Celebrate, Fx, useMotion } from '../../lib/motion';
import { DUR } from '../../theme/motionTokens';
import { useMatch } from '../../lib/useMatch';
import { matchLine } from '../../lib/phoneGames';
import { kick, take, shootoutNew, goals, type Zone, type Kick, type Shootout } from '../../lib/games16/football';

const meter = (t: number, period = 1200) => { const p = ((t % period) + period) % period / period; return p < 0.5 ? p * 2 : 2 - p * 2; };

/** route.params.gameId = a game with somebody on another phone (the server judges every kick). */
export function GameFootball({ route, navigation }: any = {}) {
  const matchId: string | undefined = route?.params?.gameId; const other: string = route?.params?.other || 'Opponent'; const myId = useSession(x => x.activeId);
  const match = useMatch<any>(matchId, navigation); const st = match.g?.state?.players ? match.g.state : null; const result = st?.result; const myTurn = match.g?.status === 'open' && !!st && st.turn === myId && !match.busy;
  const on = useConfig(x => gamesOn(x.cfg.features) && x.cfg.features.game_football === true);
  const me = useSession(s => s.accounts.find(a => a.id === s.activeId)); const mine = (me as any)?.name || 'You'; const names = matchId ? (st?.players[1] === myId ? [other, mine] : [mine, other]) : [mine, 'Friend'];
  const { width } = useWindowDimensions(); const W = Math.min(width - 32, 420), H = Math.round(W * 1.05);
  const [s, setS] = useState<Shootout>(shootoutNew); const [aim, setAim] = useState<Zone | null>(null); const [phase, setPhase] = useState<'aim' | 'power' | 'fly' | 'done'>('aim');
  const [t, setT] = useState(0); const [last, setLast] = useState<Kick | null>(null); const [party, setParty] = useState(false);
  const rm = useReduceMotion(); const raf = useRef<number | null>(null); const t0 = useRef(0);
  useEffect(() => { if (phase !== 'power' && phase !== 'fly' && phase !== 'done') return; t0.current = Date.now(); setT(0);
    const loop = () => { setT(Date.now() - t0.current); raf.current = requestAnimationFrame(loop); }; raf.current = requestAnimationFrame(loop);
    return () => { if (raf.current != null) cancelAnimationFrame(raf.current); }; }, [phase]);
  useEffect(() => { if (phase === 'fly' && t >= DUR.slow) setPhase('done'); if (phase === 'done' && t >= DUR.longer) { setPhase('aim'); setAim(null); } }, [t, phase]);
  // The other person's kick arrives from the server and plays here; my own has already played, so it is only confirmed.
  const seen = useRef<number | null>(null);
  useEffect(() => { if (!matchId || !Array.isArray(st?.kicks)) return; const n: Shootout = { kicks: st.kicks, turn: st.players?.[0] === st.turn ? 0 : 1, winner: result?.winner ? (st.players.indexOf(result.winner) as 0 | 1) : null };
    const count = n.kicks[0].length + n.kicks[1].length; const by = n.kicks[0].length > n.kicks[1].length ? 0 : 1; setS(n);
    if (seen.current != null && count > seen.current) { setLast(n.kicks[by][n.kicks[by].length - 1]); setPhase(rm ? 'done' : 'fly'); }
    seen.current = count; if (result?.winner && result.winner === myId) setParty(true); }, [match.g?.version]);
  const canAim = !matchId ? s.winner == null : myTurn;
  const moShot = useMotion('glow.game_football_shot'); const moGoal = useMotion('glow.game_football_goal'); const moSave = useMotion('glow.game_football_save'); const moWin = useMotion('glow.game_football_win');   // R124 game motions (games area, OFF), hooks before the early return
  if (!on) return <Screen><Header title={$t("app.screens.games16.Football.title", "Football")} /><OffNote text={$t("app.screens.games16.Football.this_game_is_turned_off_by_vibeloop", "This game is turned off by LoopVib.")} of={['chatGames', 'game_football']} /></Screen>;

  // Goal in perspective: posts at gx0..gx1, crossbar gy0, goal line gy1.
  const gx0 = W * 0.16, gx1 = W * 0.84, gy0 = H * 0.22, gy1 = H * 0.52; const gw = gx1 - gx0, gh = gy1 - gy0;
  const zc = (z: Zone) => ({ x: gx0 + gw * (z.col + 0.5) / 3, y: gy0 + gh * (z.row + 0.5) / 3 });
  const spot = { x: W / 2, y: H * 0.86 };
  const shoot = (power: number) => { if (!aim) return; const k = kick(aim, power);
    if (matchId) { setLast(k); setPhase(rm ? 'done' : 'fly'); seen.current = s.kicks[0].length + s.kicks[1].length + 1; match.send({ col: aim.col, row: aim.row, power }).then(ok => { if (!ok) { seen.current = null; setAim(null); setPhase('aim'); } }); return; }
    const n = take(s, k); setLast(k); setS(n); if (n.winner != null) setParty(true); setPhase(rm ? 'done' : 'fly'); };
  const v = phase === 'power' ? meter(t) : 0;
  const f = phase === 'fly' ? Math.min(1, t / DUR.slow) : phase === 'done' ? 1 : 0;
  const target = last ? (last.result === 'over' ? { x: zc(last.zone).x, y: gy0 - 40 } : last.result === 'post' ? { x: last.zone.col === 0 ? gx0 : gx1, y: zc(last.zone).y } : zc(last.zone)) : spot;
  const ball = last && phase !== 'aim' && phase !== 'power' ? { x: spot.x + (target.x - spot.x) * f, y: spot.y + (target.y - spot.y) * f - Math.sin(f * Math.PI) * 30, r: 13 - f * 7 } : { ...spot, r: 13 };
  const dive = last && phase !== 'aim' && phase !== 'power' ? zc(last.dive) : { x: W / 2, y: gy1 - gh * 0.3 };
  const kp = { x: W / 2 + (dive.x - W / 2) * f, y: (gy1 - gh * 0.3) + (dive.y - (gy1 - gh * 0.3)) * f }; const lean = (dive.x - W / 2) / (gw / 3) * 40 * f;
  const word = phase === 'done' && last ? ({ goal: 'GOAL!', saved: 'Saved!', over: 'Over the bar!', post: 'Off the post!' } as const)[last.result] : '';
  const shooter = s.turn; const dots = (i: 0 | 1) => [...s.kicks[i], ...Array(Math.max(0, 5 - s.kicks[i].length)).fill(null)];
  return <Screen><Header title={$t("app.screens.games16.Football.title", "Football")} /><View testID="game-football">
    {!matchId && navigation ? <FindPlayer game="football" navigation={navigation} /> : null}
    {matchId ? <GamePlayers other={other} route={route} /> : null}
    {matchId ? <PlayAgain g={match.g} other={other} navigation={navigation} route={route} /> : null}
    <GameRound game="football" />
    {matchId ? <Text style={[T.small, { marginBottom: S.sm }]} accessibilityLiveRegion="polite">{match.msg ?? matchLine(match.g, myTurn, myId, other)}</Text> : null}
    {matchId && match.msg ? <Btn small kind="ghost" title={$t("app.screens.games16.match.try_again", "Try again")} onPress={match.load} /> : null}
    <View style={{ flexDirection: 'row', gap: S.sm, marginBottom: S.sm }}>{([0, 1] as const).map(i => <View key={i} style={{ flex: 1, padding: S.sm, borderRadius: 14, borderWidth: shooter === i && s.winner == null ? 2 : 1, borderColor: shooter === i && s.winner == null ? '#30A46C' : C.line, backgroundColor: shooter === i && s.winner == null ? skyTint('#E6F6EC') : C.surface }}>
      <Text accessibilityLabel={shooter === i && s.winner == null ? `${names[i]}, shooting` : names[i]} numberOfLines={1} style={{ fontWeight: '700', color: C.ink }}>{names[i]}{shooter === i && s.winner == null ? <> <Icon name="play" size={13} color="#30A46C" /></> : null}</Text>
      <View style={{ flexDirection: 'row', gap: 4, marginTop: 4 }}>{dots(i).map((k, j) => <View key={j} style={{ width: 12, height: 12, borderRadius: 6, backgroundColor: !k ? C.line : k.result === 'goal' ? '#30A46C' : '#E5484D' }} />)}</View>
      <Text style={{ fontWeight: '800', fontSize: 18, color: C.ink }}>{goals(s.kicks[i])}</Text></View>)}</View>
    <View testID="game-football-pitch" style={{ alignSelf: 'center', borderRadius: 18, overflow: 'hidden' }}>
      <Svg width={W} height={H}>
        <Defs><LinearGradient id="fb-sky" x1="0" y1="0" x2="0" y2="1"><Stop offset="0" stopColor="#0B1433" /><Stop offset="1" stopColor="#24356E" /></LinearGradient>
          <RadialGradient id="fb-grass" cx="0.5" cy="0.9" r="0.9"><Stop offset="0" stopColor="#4CB35A" /><Stop offset="1" stopColor="#23752F" /></RadialGradient></Defs>
        <Rect width={W} height={H} fill="url(#fb-sky)" />
        <Path d={`M0,${H * 0.06} Q${W / 2},${-H * 0.02} ${W},${H * 0.06} V${H * 0.2} H0 Z`} fill="#323A5E" />
        {Array.from({ length: 48 }, (_, i) => <Circle key={i} cx={(i * 29) % W} cy={H * 0.08 + ((i * 11) % 22)} r={2} fill={['#FFFFFF', '#F5B400', '#E5484D', '#3E63DD'][i % 4]} opacity={0.75} />)}
        <Rect y={H * 0.2} width={W} height={H * 0.8} fill="url(#fb-grass)" />
        {[0, 1, 2, 3, 4, 5, 6].map(i => <Rect key={i} y={H * 0.2 + i * H * 0.115} width={W} height={H * 0.0575} fill="#fff" opacity={0.035} />)}
        <Path d={`M${W * 0.02},${gy1 + H * 0.16} L${W * 0.12},${gy1 + 2} H${W * 0.88} L${W * 0.98},${gy1 + H * 0.16}`} stroke="#fff" strokeWidth={2.5} fill="none" opacity={0.9} />
        <Line x1={0} y1={gy1 + 2} x2={W} y2={gy1 + 2} stroke="#fff" strokeWidth={2} opacity={0.9} />
        <Ellipse cx={spot.x} cy={spot.y + 6} rx={4} ry={2} fill="#fff" />
        {/* net */}
        <Rect x={gx0} y={gy0} width={gw} height={gh} fill="#ffffff" opacity={0.08} />
        {Array.from({ length: 17 }, (_, i) => <Line key={`v${i}`} x1={gx0 + (gw * i) / 16} y1={gy0} x2={gx0 + (gw * i) / 16} y2={gy1} stroke="#fff" strokeWidth={0.6} opacity={0.35} />)}
        {Array.from({ length: 9 }, (_, i) => <Line key={`h${i}`} x1={gx0} y1={gy0 + (gh * i) / 8} x2={gx1} y2={gy0 + (gh * i) / 8} stroke="#fff" strokeWidth={0.6} opacity={0.35} />)}
        <Path d={`M${gx0},${gy1} V${gy0} H${gx1} V${gy1}`} stroke="#F4F6FB" strokeWidth={7} fill="none" strokeLinejoin="round" />
        {/* aim zones */}
        {phase === 'aim' && canAim ? [0, 1, 2].flatMap(c => [0, 1, 2].map(r => { const z = { col: c, row: r } as Zone; const p = zc(z); const sel = aim && aim.col === c && aim.row === r;
          return <Circle key={`z${c}${r}`} cx={p.x} cy={p.y} r={Math.min(gw, gh) / 7} fill={sel ? '#F5B400' : '#ffffff'} opacity={sel ? 0.6 : 0.16} stroke="#fff" strokeWidth={1} onPress={() => { setAim(z); setPhase('power'); }} />; })) : null}
        {/* keeper */}
        <G transform={`translate(${kp.x},${kp.y}) rotate(${lean})`}>
          <Ellipse cx={0} cy={gh * 0.3 + 6} rx={16} ry={3} fill="#0004" /><Line x1={-6} y1={gh * 0.3} x2={-4} y2={8} stroke="#1F2A44" strokeWidth={6} strokeLinecap="round" /><Line x1={6} y1={gh * 0.3} x2={4} y2={8} stroke="#1F2A44" strokeWidth={6} strokeLinecap="round" />
          <Path d="M-12,10 h24 l-2,-30 h-20 z" fill="#F5B400" /><Line x1={-11} y1={-16} x2={-26} y2={-34} stroke="#F5B400" strokeWidth={6} strokeLinecap="round" /><Line x1={11} y1={-16} x2={26} y2={-34} stroke="#F5B400" strokeWidth={6} strokeLinecap="round" />
          <Circle cx={-27} cy={-36} r={5} fill="#30A46C" /><Circle cx={27} cy={-36} r={5} fill="#30A46C" /><Circle cx={0} cy={-28} r={8} fill="#8D5A3B" /></G>
        {/* ball */}
        <G><Ellipse cx={ball.x} cy={Math.max(ball.y, spot.y - (spot.y - target.y) * f) + ball.r * 0.6} rx={ball.r} ry={ball.r * 0.3} fill="#0004" />
          <Circle cx={ball.x} cy={ball.y} r={ball.r} fill="#fff" stroke="#333" strokeWidth={1} /><Path d={`M${ball.x - ball.r * 0.35},${ball.y - ball.r * 0.2} l${ball.r * 0.35},${-ball.r * 0.25} l${ball.r * 0.35},${ball.r * 0.25} l${-ball.r * 0.13},${ball.r * 0.4} h${-ball.r * 0.44} z`} fill="#222" /></G>
        {word ? <SText fontFamily={svgFace() ?? 'sans-serif'} x={W / 2} y={H * 0.66} fontSize={42} fontWeight="900" fill={last?.result === 'goal' ? '#FFFFFF' : '#FF6B6B'} stroke="#0008" strokeWidth={1} textAnchor="middle">{word}</SText> : null}
      </Svg>
      {phase === 'aim' && canAim ? <View style={{ position: 'absolute', left: 0, top: 0, width: W, height: H }} pointerEvents="box-none">{[0, 1, 2].flatMap(c => [0, 1, 2].map(r => { const z = { col: c, row: r } as Zone; const p = zc(z); const d = Math.min(gw, gh) / 3.5;
        return <Pressable key={`zp${c}${r}`} accessibilityRole="button" accessibilityLabel={`Shoot ${['top', 'middle', 'bottom'][r]} ${['left', 'centre', 'right'][c]}`} onPress={() => { setAim(z); setPhase('power'); }} style={{ position: 'absolute', left: p.x - d / 2, top: p.y - d / 2, width: d, height: d, borderRadius: d / 2 }} />; }))}</View> : null}
    </View>
    {phase === 'power' ? <Pressable hitSlop={{ top: 4, bottom: 4, left: 12, right: 12 }} accessibilityRole="button" accessibilityLabel={$t("app.screens.games16.Football.shoot", "Shoot")} onPress={() => shoot(v)} style={{ marginTop: S.sm }}>
      <Text style={T.small}>{$t("app.screens.games16.Football.power_tap_to_strike_too_much_sends_it_ov", "Power: tap to strike. Too much sends it over or off the post.")}</Text>
      <View style={{ height: 18, borderRadius: 9, backgroundColor: C.surface, borderWidth: 1, borderColor: C.line, overflow: 'hidden', marginTop: 4 }}>
        <View style={{ position: 'absolute', left: '70%', width: '22%', top: 0, bottom: 0, backgroundColor: '#E6F6EC' }} /><View style={{ width: `${Math.round(v * 100)}%`, height: '100%', backgroundColor: v > 0.92 ? '#E5484D' : v > 0.7 ? '#30A46C' : '#F5A524' }} /></View></Pressable> : null}
    <Fx on={moShot} kind="slide" changesOnly trigger={s.kicks[0].length + s.kicks[1].length}><Fx on={moGoal} kind="pop" changesOnly trigger={goals(s.kicks[0]) + goals(s.kicks[1])}><Fx on={moSave} kind="wobble" changesOnly trigger={s.kicks[0].concat(s.kicks[1]).filter(k => k.result === 'saved').length}><Fx on={moWin && s.winner != null} kind="rise" changesOnly trigger={s.winner}><Text style={[T.body, { textAlign: 'center', marginTop: S.sm, fontWeight: '700' }]}>{s.winner != null ? `${names[s.winner]} wins the shoot-out!` : phase === 'aim' ? `${names[shooter]}: tap where to shoot` : phase === 'power' ? 'Now set the power' : ''}</Text></Fx></Fx></Fx></Fx>
    {phase === 'power' ? <Btn title={$t("app.screens.games16.Football.shoot_2", "Shoot!")} onPress={() => shoot(v)} style={{ marginTop: S.sm }} /> : null}
    {!matchId && s.winner != null ? <Btn kind="ghost" title={$t("app.screens.games16.Football.new_shoot_out", "New shoot-out")} onPress={() => { setS(shootoutNew()); setLast(null); setAim(null); setPhase('aim'); setParty(false); }} style={{ marginTop: S.sm }} /> : null}
    <GameSound key={match.g?.id} cues={[['hit', s.kicks[0].length + s.kicks[1].length], ['point', goals(s.kicks[0]) + goals(s.kicks[1])], ['win', party ? 1 : 0]]} />
    <Celebrate show={party} onDone={() => setParty(false)} />
  </View></Screen>;
}
