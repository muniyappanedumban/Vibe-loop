import { svgFace } from '../../theme/skylineFonts';
import { Ev } from '../../lib/motionEvent';
import { OffNote } from '../../components/OffNote';
// R77 Volleyball (vibeloop6): 2 vs 2, you + a teammate against two computer players, drawn in code (react-native-svg): sand court,
// lines, net with posts, our own player figures, a striped ball with its shadow (height = shadow gap). Rules/flight: lib/games16/volleyball.
// Jump at the net to block their attack, or before a spike to hit harder.
// Hold the arrows to move; Bump / Set keep it on your side (3 touches max), Spike / Tip send it over. The computer team always plays at
// the hardest setting; there is no level to pick. Switch: chatGames AND game_volleyball (OFF).
import { t as $t } from '../../lib/config';
import React, { useEffect, useRef, useState } from 'react';
import { View, Text, Pressable } from 'react-native';
import Svg, { Rect, Line, G, Circle, Ellipse, Path, Defs, LinearGradient, Stop, Text as SText } from 'react-native-svg';
import { Screen, Header, Btn } from '../../components/UI';
import { C, T, S } from '../../theme/tokens';
import { useConfig } from '../../lib/config';
import { useSession } from '../../lib/api';
import { gamesOn } from '../../lib/games';
import { Celebrate, Fx, useMotion } from '../../lib/motion';
import { FindPlayer } from '../../components/FindPlayer';
import { GamePlayers } from '../../components/GamePlayers';
import { GameSound } from '../../components/GameSound';
import { PlayAgain } from '../../components/PlayAgain';
import { fourOf, phonesFor } from '../../lib/phoneGames';
import { useComputer } from '../../lib/useComputer';
import { useBoard } from '../../lib/useBoard';
import { useLiveGame } from '../../lib/useGameLink';
import { VB_LIVE, VB_LIVE4, vbNew, play, jump, high, step, ballAt, canTouch, NET_Y, type VB, type Shot } from '../../lib/games16/volleyball';
import { Glyph } from '../../components/Glyph';

const SAND = '#E8CF98', SAND2 = '#D9B978', LINE = '#FFFFFF';
const KIT = ['#3E63DD', '#5B8CFF', '#D7263D', '#F05A6A'];

function Player({ x, y, w, h, colour, far, glow, label, up = 0 }: { up?: number; x: number; y: number; w: number; h: number; colour: string; far?: boolean; glow?: boolean; label?: string }) {
  const px = x * w, ground = y * h, py = ground - up * h * 0.05, s = w * 0.042;   // off the ground by `up`, the shadow stays
  return <G>
    {glow ? <Circle cx={px} cy={py} r={w * 0.12} fill="#FFE08A" opacity={0.4} /> : null}
    <Ellipse cx={px} cy={ground + s * 1.2} rx={s * 1.1} ry={s * 0.45} fill="#0003" />
    <Rect x={px - s * 0.75} y={py - s * 0.2} width={s * 1.5} height={s * 1.5} rx={s * 0.5} fill={colour} />
    <Circle cx={px} cy={py - s * 0.75} r={s * 0.62} fill="#D9A07A" />
    <Path d={`M${px - s * 0.62},${py - s * 0.95} Q${px},${py - s * 1.7} ${px + s * 0.62},${py - s * 0.95}`} fill="#2B1B10" />
    <Line x1={px - s * 0.75} y1={py} x2={px - s * 1.3} y2={py + (far ? s : -s)} stroke="#D9A07A" strokeWidth={s * 0.3} strokeLinecap="round" />
    <Line x1={px + s * 0.75} y1={py} x2={px + s * 1.3} y2={py + (far ? s : -s)} stroke="#D9A07A" strokeWidth={s * 0.3} strokeLinecap="round" />
    {label ? <SText x={px} y={py + s * 2.6} fill="#3A2A12" fontSize={11} fontFamily={svgFace() ?? 'sans-serif'} textAnchor="middle">{label}</SText> : null}
  </G>;
}

const pick = (game?: string) => (phonesFor(game) === 4 ? VB_LIVE4 : VB_LIVE);
/** route.params.gameId = a live game with somebody on another phone, each with a teammate, or with three others, two against two. Otherwise you play the computer. */
export function GameVolleyball({ route, navigation }: any = {}) {
  const matchId: string | undefined = route?.params?.gameId; const single: string = matchId ? route?.params?.other || 'Opponent' : 'Computer team';
  const on = useConfig(x => gamesOn(x.cfg.features) && x.cfg.features.game_volleyball === true);
  const me = useSession(s => s.accounts.find(a => a.id === s.activeId)); const myName = (me as any)?.name || 'You';
  const fit = useBoard(360, 1.5), { W, H } = fit;
  const [s, setS] = useState<VB>(() => vbNew(Math.floor(Math.random() * 1e6)));
  const ease = useComputer('volleyball', on && !matchId); const [party, setParty] = useState(false); const [line, setLine] = useState<string | null>(null);
  const cur = useRef(s); cur.current = s; const dir = useRef({ move: 0, fwd: 0 }); const raf = useRef<number | null>(null); const last = useRef(Date.now());
  const live = useLiveGame<VB>(matchId, on, navigation, pick, cur, setS, () => setParty(true)); const playing = !matchId || live.playing; const put = useRef(live.put); put.current = live.put;
  useEffect(() => {
    if (!on || !playing) return;
    const tick = () => { const now = Date.now(); const dt = Math.min(0.05, (now - last.current) / 1000); last.current = now; if (!matchId) cur.current.ease = ease.current;
      const n = step(cur.current, dt, dir.current.move, dir.current.fwd); if (n !== cur.current) { const won = n.winner === 0 && cur.current.winner == null; put.current(n); if (won) setParty(true); }
      raf.current = requestAnimationFrame(tick); };
    raf.current = requestAnimationFrame(tick);
    return () => { if (raf.current != null) cancelAnimationFrame(raf.current); };
  }, [on, playing]);
  const moServe = useMotion('glow.game_volleyball_serve'); const moSpike = useMotion('glow.game_volleyball_spike'); const moPoint = useMotion('glow.game_volleyball_point'); const moWin = useMotion('glow.game_volleyball_win'); const moBlock = useMotion('glow.game_volleyball_block'); const moTurn = useMotion('glow.game_volleyball_rotation');   // R124 game motions (games area, OFF), hooks before the early return
  if (!on) return <Screen><Header title={$t("app.screens.games16.Volleyball.title", "Volleyball")} /><OffNote text={$t("app.screens.games16.Volleyball.this_game_is_turned_off_by_vibeloop", "This game is turned off by LoopVib.")} of={['chatGames', 'game_volleyball']} /></Screen>;
  const p = ballAt(s); const mine = canTouch(s, 0); const serving = !s.ball && s.server === 0 && (!s.four || s.four.srv === 0) && s.winner == null;
  const doShot = (k: Shot) => { const aim = s.pl[2].x + s.pl[3].x > 1 ? 0.12 : 0.88; put.current(play(cur.current, k, aim)); };
  const hold = (m: number, f: number) => ({ onPressIn: () => { dir.current = { move: m, fwd: f }; }, onPressOut: () => { dir.current = { move: 0, fwd: 0 }; } });
  const lift = p ? p.z * H * 0.05 : 0;
  const four = fourOf(live.g, me?.id, route?.params?.people, $t("app.screens.games16.Volleyball.partner", "Partner"), $t("app.screens.games16.Volleyball.opponent", "Opponent"));
  const other = four ? `${four[1].name} & ${four[2].name}` : single, somebody = four ? $t("app.screens.games16.Volleyball.somebody", "Somebody") : other;
  const notice = live.notice(four ? $t("app.screens.games16.Volleyball.other_side", "The other side") : other);
  if (notice) return <Screen><Header title={$t("app.screens.games16.Volleyball.title", "Volleyball")} />{matchId && s.winner != null ? <Text style={T.h2}>{`${s.score[0]} : ${s.score[1]}`}</Text> : null}<Text style={T.small}>{notice}</Text>{live.failed ? <Btn small kind="ghost" title={$t("app.screens.games16.match.try_again", "Try again")} onPress={live.load} /> : null}<PlayAgain g={live.g} other={somebody} navigation={navigation} route={route} /></Screen>;
  return <Screen><Header title={$t("app.screens.games16.Volleyball.title", "Volleyball")} /><View testID="game-volleyball" onLayout={fit.top}>
    {matchId || !navigation ? null : <View style={{ flexDirection: 'row', flexWrap: 'wrap', columnGap: 8 }}>
      {line === 'volleyball4' ? null : <FindPlayer game="volleyball" navigation={navigation} onWait={w => setLine(x => (w ? 'volleyball' : x === 'volleyball' ? null : x))} />}
      {line === 'volleyball' ? null : <FindPlayer game="volleyball4" navigation={navigation} onWait={w => setLine(x => (w ? 'volleyball4' : x === 'volleyball4' ? null : x))} />}
    </View>}
    {matchId ? <GamePlayers other={other} route={route} four={four} /> : null}
    {matchId && !live.here ? <Text accessibilityRole="alert" style={[T.small, { marginBottom: S.sm }]}>{`${somebody} isn't answering. The game goes on when they're back.`}</Text> : null}
    <View style={{ flexDirection: 'row', gap: S.sm, marginBottom: S.sm }}>{[[four ? `${myName} & ${four[0].name}` : `${myName} + teammate`, 0, KIT[0]], [other, 1, KIT[2]]].map(([n, i, col]) =>
      <View key={String(i)} style={{ flex: 1, padding: S.sm, borderRadius: 14, borderWidth: 1, borderColor: C.line, backgroundColor: C.surface, flexDirection: 'row', alignItems: 'center', gap: 8 }}>
        <View style={{ width: 26, height: 26, borderRadius: 13, backgroundColor: col as string }} /><View style={{ flex: 1, minWidth: 0 }}>
          <Text numberOfLines={1} style={{ fontWeight: '700', color: C.ink }}>{n}</Text><Text style={{ fontSize: 22, fontWeight: '800', color: C.ink }}>{s.score[i as 0 | 1]}</Text></View></View>)}</View>
    <View testID="game-volleyball-board" onLayout={fit.board} style={{ alignSelf: 'center', borderRadius: 16, overflow: 'hidden' }}>
      <Svg width={W} height={H} viewBox={`0 0 ${W} ${H}`}>
        <Defs><LinearGradient id="sd" x1="0" y1="0" x2="1" y2="1"><Stop offset="0" stopColor={SAND} /><Stop offset="1" stopColor={SAND2} /></LinearGradient></Defs>
        <Rect width={W} height={H} fill="url(#sd)" />
        <Rect x={6} y={6} width={W - 12} height={H - 12} fill="none" stroke={LINE} strokeWidth={3} />
        <Line x1={6} y1={H * 0.33} x2={W - 6} y2={H * 0.33} stroke={LINE} strokeWidth={2} /><Line x1={6} y1={H * 0.67} x2={W - 6} y2={H * 0.67} stroke={LINE} strokeWidth={2} />
        <Rect x={0} y={NET_Y * H - 6} width={W} height={12} fill="#1B1B1B22" />
        {Array.from({ length: 24 }, (_, i) => <Line key={i} x1={(i / 24) * W} y1={NET_Y * H - 6} x2={(i / 24) * W} y2={NET_Y * H + 6} stroke="#333" strokeWidth={0.6} />)}
        <Line x1={0} y1={NET_Y * H - 6} x2={W} y2={NET_Y * H - 6} stroke="#FFFFFF" strokeWidth={3} />
        <Circle cx={4} cy={NET_Y * H} r={4} fill="#555" /><Circle cx={W - 4} cy={NET_Y * H} r={4} fill="#555" />
        {[2, 3].map(i => <Player key={i} x={s.pl[i].x} y={s.pl[i].y} w={W} h={H} colour={KIT[i]} up={high(s, i)} far />)}
        <Player x={s.pl[1].x} y={s.pl[1].y} w={W} h={H} colour={KIT[1]} up={high(s, 1)} label={four ? four[0].name : $t("app.screens.games16.Volleyball.teammate", "teammate")} />
        <Player x={s.pl[0].x} y={s.pl[0].y} w={W} h={H} colour={KIT[0]} up={high(s, 0)} glow={mine} label={$t("app.screens.games16.Volleyball.you", "you")} />
        {p ? <G>
          <Ellipse cx={p.x * W} cy={p.y * H} rx={7} ry={3} fill="#0004" />
          <G transform={`translate(${p.x * W},${p.y * H - lift})`}>
            <Circle r={8} fill="#FFFFFF" stroke="#C9C2B0" strokeWidth={1} />
            <Path d="M-8,0 Q0,-6 8,0" fill="none" stroke="#2F6FDB" strokeWidth={2} /><Path d="M-6,5 Q0,0 6,5" fill="none" stroke="#F2C230" strokeWidth={2} />
          </G>
        </G> : null}
        {matchId ? null : inLines($t("app.screens.games16.Volleyball.the_computer_can_mis_aim_slightly_like_a", "The computer can mis-aim slightly, like a person."), W < 250 ? 2 : 1).map((x, i) => <SText key={i} x={W - 10} y={16 + i * 12} fill="#5A4420" fontSize={11} fontFamily={svgFace() ?? 'sans-serif'} textAnchor="end">{x}</SText>)}
        <SText x={10} y={H - 12} fill="#5A4420" fontSize={11} fontFamily={svgFace() ?? 'sans-serif'}>{s.ball && s.ball.side === 0 ? `Touches: ${s.touches} of 3` : ''}</SText>
      </Svg>
    </View>
    <View onLayout={fit.under}>
    <Fx on={moBlock && s.ball?.kind === 'block'} kind="wobble" changesOnly trigger={s.ball?.t0}><Fx on={moTurn} kind="slide" changesOnly trigger={s.four ? s.four.srv : s.server}><Fx on={moServe && s.ball?.kind === 'serve'} kind="slide" changesOnly trigger={s.ball?.t0}><Fx on={moSpike && s.ball?.kind === 'spike'} kind="wobble" changesOnly trigger={s.ball?.t0}><Fx on={moPoint} kind="pop" changesOnly trigger={s.score[0] + s.score[1]}><Fx on={moWin && s.winner != null} kind="rise" changesOnly trigger={s.winner}><Text style={[T.small, { textAlign: 'center', marginTop: 6 }]}>{s.winner != null ? s.msg : serving ? 'Your serve.' : mine ? 'Your ball: play it!' : s.msg || (s.ball?.side === 1 && s.ball.kind !== 'serve' ? $t("app.screens.games16.Volleyball.jump_to_block", "Jump at the net to block their spike.") : s.four && s.ball?.side === 0 && s.ball.to === 1 ? $t("app.screens.games16.Volleyball.partner_has_it", "Your partner has this one.") : 'Move to the ball.')}</Text></Fx></Fx></Fx></Fx></Fx></Fx>
    {s.winner == null ? <>
      <View style={{ flexDirection: 'row', justifyContent: 'center', gap: 6, marginTop: S.sm }}>
        <Pressable accessibilityRole="button" accessibilityLabel={$t("app.screens.games16.Volleyball.move_left", "Move left")} {...hold(-1, 0)} style={pad}><Glyph t="back" style={padT} /></Pressable>
        <Pressable accessibilityRole="button" accessibilityLabel={$t("app.screens.games16.Volleyball.move_to_the_net", "Move to the net")} {...hold(0, -1)} style={pad}><Glyph t="up" style={padT} /></Pressable>
        <Pressable accessibilityRole="button" accessibilityLabel={$t("app.screens.games16.Volleyball.move_back", "Move back")} {...hold(0, 1)} style={pad}><Glyph t="down" style={padT} /></Pressable>
        <Pressable accessibilityRole="button" accessibilityLabel={$t("app.screens.games16.Volleyball.move_right", "Move right")} {...hold(1, 0)} style={pad}><Glyph t="chevron" style={padT} /></Pressable>
        {serving ? null : <Pressable accessibilityRole="button" onPress={() => put.current(jump(cur.current))} style={pad}><Text maxFontSizeMultiplier={1.2} style={{ fontWeight: '700', color: '#22201C' }}>{$t("app.screens.games16.Volleyball.jump", "Jump")}</Text></Pressable>}
      </View>
      <View style={{ flexDirection: 'row', flexWrap: 'wrap', justifyContent: 'center', gap: 6, marginTop: S.sm }}>
        {serving ? <Btn small title={$t("app.screens.games16.Volleyball.serve", "Serve")} kind="prism" onPress={() => doShot('serve')} /> :
          (['bump', 'set', 'spike', 'tip'] as Shot[]).map(k => <Btn small key={k} title={k[0].toUpperCase() + k.slice(1)} kind={mine ? 'prism' : 'ghost'} onPress={() => doShot(k)} />)}
      </View>
    </> : matchId ? null : <Ev motionKey="glow.game_shared_rematch" kind="rise"><Btn title={$t("app.screens.games16.Volleyball.play_again", "Play again")} onPress={() => { const n = vbNew(Math.floor(Math.random() * 1e6)); cur.current = n; setS(n); }} style={{ marginTop: S.sm }} /></Ev>}
    </View>
    <GameSound key={live.g?.id} cues={[['hit', s.ball?.t0 ?? 0], ['point', s.score[0] + s.score[1]], ['win', party ? 1 : 0]]} />
    <Celebrate show={party} onDone={() => setParty(false)} />
  </View></Screen>;
}

/** Words in so many lines of about the same length. */
const inLines = (t: string, n: number) => { const i = n < 2 ? -1 : t.indexOf(' ', t.length / 2); return i < 0 ? [t] : [t.slice(0, i), t.slice(i + 1)]; };
const pad = { flex: 1, maxWidth: 58, height: 52, borderRadius: 14, borderWidth: 1, borderColor: '#D9D3C4', backgroundColor: '#FFFFFF', alignItems: 'center' as const, justifyContent: 'center' as const };
const padT = { fontSize: 22, fontWeight: '800' as const, color: '#22201C' };
