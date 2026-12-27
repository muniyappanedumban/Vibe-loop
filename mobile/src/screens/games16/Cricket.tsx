import { sayWith } from '../../lib/sayWith';
import { svgFace } from '../../theme/skylineFonts';
import { skyTint } from '../../theme/skylineTheme';
import { OffNote } from '../../components/OffNote';
// R77/R79 first playable: Cricket batting, behind-the-batter 2.5D view drawn in code (stadium, pitch in perspective, stumps, bowler,
// ball with bounce and shadow). Tap anywhere as the ball arrives. Always the hardest level, no difficulty UI. Two innings, 2 overs, 3 wickets.
// The moving ball IS the game, so it moves even with Reduce Motion; the shot's flight and celebrations are skipped. Switch: chatGames AND game_cricket (OFF).
import { Icon } from '../../components/Icon';
import { t as $t } from '../../lib/config';
import React, { useEffect, useRef, useState } from 'react';
import { View, Text, Pressable, useWindowDimensions } from 'react-native';
import Svg, { Rect, Circle, G, Line, Path, Ellipse, Polygon, Defs, LinearGradient, RadialGradient, Stop, Text as SText } from 'react-native-svg';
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
import { delivery, play, matchNew, record, ballNo, overs, OVERS, WICKETS, type Ball, type Shot, type Match } from '../../lib/games16/cricket';
import { plural } from '../../lib/plural';

const BOUNCE: Record<Ball['length'], number> = { full: 0.86, good: 0.72, short: 0.55 };
const LINE_X: Record<Ball['line'], number> = { leg: -0.09, middle: 0, off: 0.07, wide: 0.17 };
const RUNUP = DUR.long;   // the bowler's run-up before release

/** route.params.gameId = a game with somebody on another phone (the server judges every ball). */
export function GameCricket({ route, navigation }: any = {}) {
  const matchId: string | undefined = route?.params?.gameId; const other: string = route?.params?.other || 'Opponent'; const myId = useSession(x => x.activeId);
  const match = useMatch<any>(matchId, navigation); const st = match.g?.state?.players ? match.g.state : null; const result = st?.result; const myTurn = match.g?.status === 'open' && !!st && st.turn === myId && !match.busy;
  const on = useConfig(x => gamesOn(x.cfg.features) && x.cfg.features.game_cricket === true);
  const me = useSession(s => s.accounts.find(a => a.id === s.activeId)); const mine = (me as any)?.name || 'You'; const names = matchId ? (st?.players[1] === myId ? [other, mine] : [mine, other]) : [mine, 'Friend'];
  const { width } = useWindowDimensions(); const W = Math.min(width - 32, 420), H = Math.round(W * 1.15);
  const [m, setM] = useState<Match>(matchNew); const [phase, setPhase] = useState<'ready' | 'runup' | 'ball' | 'shot'>('ready'); const [t, setT] = useState(0);
  const [shot, setShot] = useState<Shot | null>(null); const [party, setParty] = useState(false);
  const rm = useReduceMotion(); const raf = useRef<number | null>(null); const t0 = useRef(0); const tapped = useRef<number | null>(null);
  const b = delivery(ballNo(m));
  useEffect(() => { if (phase === 'ready') return; t0.current = Date.now(); const loop = () => { setT(Date.now() - t0.current); raf.current = requestAnimationFrame(loop); }; raf.current = requestAnimationFrame(loop);
    return () => { if (raf.current != null) cancelAnimationFrame(raf.current); }; }, [phase]);
  useEffect(() => {
    if (phase === 'runup' && t >= RUNUP) { tapped.current = null; setT(0); setPhase('ball'); }   // t restarts with each phase: a stale clock must not end the ball at once
    if (phase === 'ball' && t >= b.arriveMs + 260) finish(play(b, tapped.current));
    if (phase === 'shot' && t >= (rm ? 0 : DUR.longer)) { setT(0); setPhase('ready'); }
  }, [t, phase]);
  // The other person's ball arrives from the server and plays here; my own has already played, so it is only confirmed.
  const seen = useRef<number | null>(null);
  useEffect(() => { if (!matchId || !Array.isArray(st?.inn)) return; const n: Match = { inn: st.inn, batting: st.batting, over: !!result, winner: result?.winner ? (st.players.indexOf(result.winner) as 0 | 1) : null, tie: !!result?.draw };
    const count = n.inn[0].balls + n.inn[1].balls; setM(n);
    if (seen.current != null && count > seen.current) { const log = n.inn[n.inn[1].balls ? 1 : 0].log; setShot(log[log.length - 1]); setT(0); setPhase('shot'); }
    seen.current = count; if (result?.winner && result.winner === myId) setParty(true); }, [match.g?.version]);
  const canBat = !matchId || myTurn;
  const moBowl = useMotion('glow.game_cricket_bowl'); const moHit = useMotion('glow.game_cricket_hit'); const moBoundary = useMotion('glow.game_cricket_four_six'); const moWicket = useMotion('glow.game_cricket_wicket'); const moOver = useMotion('glow.game_cricket_over_done'); const moWin = useMotion('glow.game_cricket_win');   // R124 game motions (games area, OFF), hooks before the early return
  if (!on) return <Screen><Header title={$t("app.screens.games16.Cricket.title", "Cricket")} /><OffNote text={$t("app.screens.games16.Cricket.this_game_is_turned_off_by_vibeloop", "This game is turned off by LoopVib.")} of={['chatGames', 'game_cricket']} /></Screen>;
  function finish(s: Shot) {
    if (matchId) { setShot(s); setT(0); setPhase('shot'); seen.current = m.inn[0].balls + m.inn[1].balls + 1; match.send({ tap: tapped.current }).then(ok => { if (!ok) { seen.current = null; setShot(null); setPhase('ready'); } }); return; }
    const n = record(m, s); setShot(s); setM(n); setT(0); setPhase('shot'); if (n.over && n.winner != null) setParty(true); }
  const swing = () => { if (phase === 'ball' && tapped.current == null) { tapped.current = t; if (t >= b.arriveMs - 120) finish(play(b, t)); } };
  const bowl = () => { if (phase === 'ready' && !m.over && canBat) { setShot(null); setT(0); setPhase('runup'); } };

  // Perspective: far crease at the top (yT), batter's crease at the bottom (yB).
  const cx = W / 2, yT = H * 0.30, yB = H * 0.86, wT = W * 0.10, wB = W * 0.34;
  const at = (p: number, dx: number) => { const y = yT + (yB - yT) * p; const w = wT + (wB - wT) * p; return { x: cx + dx * (w / wB) * W * 1.1, y, s: w / wB }; };
  const p = phase === 'ball' ? Math.min(1.15, t / b.arriveMs) : 0; const bp = BOUNCE[b.length];
  const h = p < bp ? (1 - p / bp) * 46 : (p - bp) * 70;   // height above the pitch (px at the batter's end)
  const ball = at(p, LINE_X[b.line] * Math.min(1, p * 1.2));
  const batAngle = phase === 'ball' && tapped.current != null ? -40 + Math.min(1, (t - tapped.current) / 120) * 140 : phase === 'shot' && shot && shot.quality !== 'miss' ? 100 : -40;
  const inn = m.inn[m.batting]; const target = m.batting === 1 ? m.inn[0].runs + 1 : null;
  const word = !shot ? (m.batting === 1 ? `${names[1]} needs ${target! - inn.runs} from ${OVERS * 6 - inn.balls} balls` : 'Tap Bowl, then tap the field as the ball reaches the bat.')
    : shot.out ? (shot.how === 'caught' ? 'Edged and caught behind!' : shot.how === 'lbw' ? 'Plumb in front: LBW!' : 'Bowled him!') : shot.kind === 'six' ? 'SIX!' : shot.kind === 'four' ? 'FOUR!' : shot.kind === 'dot' ? 'Left alone. Dot ball.' : `${shot.runs} ${plural(shot.runs, $t("app.screens.games16.Cricket.run_one", "run"), $t("app.screens.games16.Cricket.run_other", "runs"))}`;
  const fly = phase === 'shot' && shot && !shot.out && shot.runs >= 4 && !rm ? Math.min(1, t / DUR.longer) : 0;
  return <Screen><View testID="game-cricket">
    {!matchId && navigation ? <FindPlayer game="cricket" navigation={navigation} /> : null}
    {matchId ? <GamePlayers other={other} route={route} /> : null}
    {matchId ? <PlayAgain g={match.g} other={other} navigation={navigation} route={route} /> : null}
    <GameRound game="cricket" />
    {matchId ? <Text style={[T.small, { marginBottom: S.sm }]} accessibilityLiveRegion="polite">{match.msg ?? matchLine(match.g, myTurn, myId, other)}</Text> : null}
    {matchId && match.msg ? <Btn small kind="ghost" title={$t("app.screens.games16.match.try_again", "Try again")} onPress={match.load} /> : null}
    <View style={{ flexDirection: 'row', gap: S.sm, marginBottom: S.sm }}>{names.map((n, i) => { const I = m.inn[i]; return <View key={i} style={{ flex: 1, padding: S.sm, borderRadius: 14, borderWidth: m.batting === i && !m.over ? 2 : 1, borderColor: m.batting === i && !m.over ? '#3E63DD' : C.line, backgroundColor: m.batting === i && !m.over ? skyTint('#E8EEFD') : C.surface }}>
      <Text accessibilityLabel={m.batting === i && !m.over ? `${n}, batting` : n} numberOfLines={1} style={{ fontWeight: '700', color: C.ink }}>{n}{m.batting === i && !m.over ? <> <Icon name="play" size={13} color="#3E63DD" /></> : null}</Text><Text style={{ fontWeight: '800', fontSize: 18, color: C.ink }}>{I.runs}/{I.wkts}</Text><Text style={T.small}>{sayWith($t('app.screens.games16.Cricket.of_x', "{y} of {x} overs"), OVERS, overs(I.balls))}</Text></View>; })}</View>
    <Pressable testID="game-cricket-field" accessibilityRole="button" accessibilityLabel={phase === 'ball' ? 'Swing' : 'Bowl'} onPress={phase === 'ball' ? swing : bowl} style={{ alignSelf: 'center', borderRadius: 18, overflow: 'hidden' }}>
      <Svg width={W} height={H}>
        <Defs><LinearGradient id="ck-sky" x1="0" y1="0" x2="0" y2="1"><Stop offset="0" stopColor="#0F1C4D" /><Stop offset="1" stopColor="#2B4C9B" /></LinearGradient>
          <RadialGradient id="ck-grass" cx="0.5" cy="0.7" r="0.8"><Stop offset="0" stopColor="#5DBB4C" /><Stop offset="1" stopColor="#2F7D32" /></RadialGradient>
          <LinearGradient id="ck-pitch" x1="0" y1="0" x2="0" y2="1"><Stop offset="0" stopColor="#D8C08A" /><Stop offset="1" stopColor="#E7D3A2" /></LinearGradient></Defs>
        <Rect width={W} height={H} fill="url(#ck-sky)" />
        {[0.12, 0.38, 0.62, 0.88].map((f, i) => <G key={i}><Line x1={W * f} y1={H * 0.02} x2={W * f} y2={H * 0.16} stroke="#9AA7C7" strokeWidth={2} /><Ellipse cx={W * f} cy={H * 0.02} rx={14} ry={5} fill="#FFF8D6" /><Ellipse cx={W * f} cy={H * 0.03} rx={40} ry={16} fill="#FFF8D6" opacity={0.12} /></G>)}
        <Path d={`M0,${H * 0.18} Q${W / 2},${H * 0.08} ${W},${H * 0.18} V${H * 0.26} H0 Z`} fill="#3B3F5C" />
        {Array.from({ length: 40 }, (_, i) => <Circle key={i} cx={(i * 37) % W} cy={H * 0.17 + ((i * 13) % 14)} r={2} fill={['#E5484D', '#F5B400', '#FFFFFF', '#30A46C'][i % 4]} opacity={0.8} />)}
        <Rect y={H * 0.24} width={W} height={H * 0.76} fill="url(#ck-grass)" />
        {[0, 1, 2, 3, 4, 5].map(i => <Path key={i} d={`M${cx - W * (0.06 + i * 0.12)},${H * 0.24} L${cx - W * (0.2 + i * 0.4)},${H} H${cx - W * (0.14 + i * 0.4)} L${cx - W * (0.0 + i * 0.12)},${H * 0.24} Z`} fill="#ffffff" opacity={i % 2 ? 0.04 : 0} />)}
        <Polygon points={`${cx - wT},${yT - 14} ${cx + wT},${yT - 14} ${cx + wB},${yB + 26} ${cx - wB},${yB + 26}`} fill="url(#ck-pitch)" />
        <Line x1={cx - wT * 1.3} y1={yT} x2={cx + wT * 1.3} y2={yT} stroke="#fff" strokeWidth={1.5} /><Line x1={cx - wB * 1.2} y1={yB} x2={cx + wB * 1.2} y2={yB} stroke="#fff" strokeWidth={3} />
        {[-1, 0, 1].map(k => <Line key={`ts${k}`} x1={cx + k * 4} y1={yT} x2={cx + k * 4} y2={yT - 16} stroke="#F2E6C9" strokeWidth={2} />)}
        {/* bowler: runs in from the top, arm over at release */}
        {(() => { const run = phase === 'runup' ? Math.min(1, t / RUNUP) : 1; const by = yT - 60 + run * 40, bx = cx + 10; const arm = phase === 'runup' && run > 0.8 ? -2.6 + (run - 0.8) * 12 : 0.6;
          return <G><Ellipse cx={bx} cy={by + 2} rx={8} ry={2} fill="#0004" /><Line x1={bx - 3} y1={by} x2={bx - 2} y2={by - 12} stroke="#E9EEF7" strokeWidth={3} /><Line x1={bx + 3} y1={by} x2={bx + 2} y2={by - 12} stroke="#E9EEF7" strokeWidth={3} />
            <Path d={`M${bx - 5},${by - 12} h10 l-1,-12 h-8 z`} fill="#E5484D" /><Circle cx={bx} cy={by - 28} r={4.5} fill="#8D5A3B" /><Line x1={bx} y1={by - 22} x2={bx + Math.cos(arm) * 12} y2={by - 22 + Math.sin(arm) * 12} stroke="#8D5A3B" strokeWidth={2.5} strokeLinecap="round" /></G>; })()}
        {/* the ball: shadow on the pitch, then the ball above it */}
        {phase === 'ball' && p <= 1.15 ? <G><Ellipse cx={ball.x} cy={ball.y} rx={5 * ball.s + 1} ry={2 * ball.s + 0.5} fill="#0005" /><Circle cx={ball.x} cy={ball.y - h * ball.s} r={4 * ball.s + 2} fill="#C1121F" stroke="#7A0A12" strokeWidth={1} /><Line x1={ball.x - 3 * ball.s} y1={ball.y - h * ball.s} x2={ball.x + 3 * ball.s} y2={ball.y - h * ball.s} stroke="#FFE3E3" strokeWidth={0.8} /></G> : null}
        {fly > 0 && shot ? (() => { const tx = cx + shot.dir * W * 0.7, ty = H * 0.22; const x = cx + (tx - cx) * fly, y = yB - 30 + (ty - (yB - 30)) * fly - Math.sin(fly * Math.PI) * (shot.kind === 'six' ? 120 : 30); return <Circle cx={x} cy={y} r={6 - fly * 3} fill="#C1121F" />; })() : null}
        {/* stumps at the batter's end and the batter */}
        {[-1, 0, 1].map(k => <Line key={`bs${k}`} x1={cx + k * 9} y1={yB + 10} x2={cx + k * 9} y2={yB - 40} stroke={shot?.how === 'bowled' && phase === 'shot' ? '#FFD166' : '#F2E6C9'} strokeWidth={4} strokeLinecap="round" transform={shot?.how === 'bowled' && phase === 'shot' ? `rotate(${k * 18} ${cx + k * 9} ${yB + 10})` : undefined} />)}
        <G><Ellipse cx={cx - 34} cy={yB + 30} rx={22} ry={6} fill="#0004" /><Line x1={cx - 42} y1={yB + 28} x2={cx - 40} y2={yB - 8} stroke="#F4F6FB" strokeWidth={8} strokeLinecap="round" /><Line x1={cx - 26} y1={yB + 28} x2={cx - 28} y2={yB - 8} stroke="#F4F6FB" strokeWidth={8} strokeLinecap="round" />
          <Path d={`M${cx - 48},${yB - 8} h28 l-2,-40 h-24 z`} fill={m.batting ? '#E5484D' : '#3E63DD'} /><Circle cx={cx - 34} cy={yB - 60} r={11} fill="#1F2A44" /><Rect x={cx - 44} y={yB - 62} width={20} height={6} rx={2} fill="#9AA7C7" />
          <G transform={`rotate(${batAngle} ${cx - 22} ${yB - 30})`}><Rect x={cx - 24} y={yB - 30} width={8} height={46} rx={3} fill="#E3B76F" stroke="#9C6B2F" strokeWidth={1} /><Rect x={cx - 23} y={yB - 44} width={6} height={16} rx={2} fill="#2B2D6E" /></G></G>
        {phase === 'shot' && shot ? <SText fontFamily={svgFace() ?? 'sans-serif'} x={cx} y={H * 0.5} fontSize={shot.kind === 'six' || shot.kind === 'four' || shot.out ? 40 : 22} fontWeight="900" fill={shot.out ? '#FF6B6B' : '#FFFFFF'} stroke="#0008" strokeWidth={1} textAnchor="middle">{shot.out ? 'OUT' : shot.kind === 'six' ? 'SIX' : shot.kind === 'four' ? 'FOUR' : shot.runs ? `${shot.runs}` : '•'}</SText> : null}
        <SText fontFamily={svgFace() ?? 'sans-serif'} x={10} y={H - 10} fontSize={11} fill="#fff" opacity={0.85}>{b.speed * 3.6 | 0} {$t("app.screens.games16.Cricket.km_h", "km/h ·")} {b.length} · {b.line === 'wide' ? 'wide of off' : `${b.line} stump`}</SText>
      </Svg>
    </Pressable>
    <Fx on={moBowl} kind="slide" changesOnly trigger={m.inn[0].balls + m.inn[1].balls}><Fx on={moHit} kind="pop" changesOnly trigger={m.inn[0].runs + m.inn[1].runs}><Fx on={moBoundary} kind="stamp" changesOnly trigger={m.inn[0].log.concat(m.inn[1].log).filter(x => x.kind === 'four' || x.kind === 'six').length}><Fx on={moWicket} kind="wobble" changesOnly trigger={m.inn[0].wkts + m.inn[1].wkts}><Fx on={moOver} kind="slide" changesOnly trigger={Math.floor(m.inn[0].balls / 6) + Math.floor(m.inn[1].balls / 6)}><Fx on={moWin && m.over} kind="rise" changesOnly trigger={m.over}><Text style={[T.body, { textAlign: 'center', marginTop: S.sm, fontWeight: '700' }]}>{m.over ? (m.tie ? 'A tie!' : `${names[m.winner!]} wins!`) : word}</Text></Fx></Fx></Fx></Fx></Fx></Fx>
    {!m.over ? <Btn title={phase === 'ball' ? 'Swing!' : phase === 'runup' ? 'Bowler running in…' : `Bowl · ball ${inn.balls + 1}`} disabled={phase === 'runup' || phase === 'shot' || (phase === 'ready' && !canBat)} onPress={phase === 'ball' ? swing : bowl} style={{ marginTop: S.sm }} />
      : matchId ? null : <Btn kind="ghost" title={$t("app.screens.games16.Cricket.new_match", "New match")} onPress={() => { setM(matchNew()); setShot(null); setParty(false); setPhase('ready'); }} style={{ marginTop: S.sm }} />}
    <Text style={[T.small, { textAlign: 'center', marginTop: 6 }]}>{OVERS} {$t("app.screens.games16.Cricket.overs_2", "overs,")} {WICKETS} {$t("app.screens.games16.Cricket.wickets_each_timing_is_everything", "wickets each. Timing is everything.")}</Text>
    <GameSound key={match.g?.id} cues={[['hit', m.inn[0].runs + m.inn[1].runs], ['out', m.inn[0].wkts + m.inn[1].wkts], ['win', party ? 1 : 0]]} />
    <Celebrate show={party} onDone={() => setParty(false)} />
  </View></Screen>;
}
