// R77 Badminton (vibeloop6): singles or doubles against the computer, drawn in code (react-native-svg): green court with real lines, net,
// our own player characters, a feathered shuttle with its shadow (height = shadow gap). Rules/flight: lib/games16/badminton.
// Hold the arrows to move; tap Clear / Drop / Drive / Smash when the shuttle is in your reach (the ring glows). The computer always
// plays at the hardest setting; there is no level to pick. Switch: chatGames AND game_badminton (OFF).
import { Ev } from '../../lib/motionEvent';
import { svgFace } from '../../theme/skylineFonts';
import { t as $t } from '../../lib/config';
import React, { useEffect, useRef, useState } from 'react';
import { View, Text, Pressable } from 'react-native';
import Svg, { Rect, Line, G, Circle, Ellipse, Path, Defs, LinearGradient, Stop, Text as SText } from 'react-native-svg';
import { Screen, Header, Btn } from '../../components/UI';
import { OffNote } from '../../components/OffNote';
import { C, T, S } from '../../theme/tokens';
import { useConfig } from '../../lib/config';
import { useSession } from '../../lib/api';
import { gamesOn } from '../../lib/games';
import { Celebrate, Fx, useMotion } from '../../lib/motion';
import { FindPlayer } from '../../components/FindPlayer';
import { GamePlayers } from '../../components/GamePlayers';
import { GameSound } from '../../components/GameSound';
import { PlayAgain } from '../../components/PlayAgain';
import { fourOf } from '../../lib/phoneGames';
import { useComputer } from '../../lib/useComputer';
import { useBoard } from '../../lib/useBoard';
import { useLiveGame } from '../../lib/useGameLink';
import { BAD_LIVE, BAD_LIVE4, badDoubles, badNew, myServe, openX, hit, step, shuttle, reach, NET_Y, type Bad, type Shot } from '../../lib/games16/badminton';
import { Glyph } from '../../components/Glyph';

const COURT = '#2E8B57', COURT2 = '#267A4C', LINE = '#F4F1E8';

function Player({ x, y, w, h, colour, far, glow }: { x: number; y: number; w: number; h: number; colour: string; far?: boolean; glow?: boolean }) {
  const px = x * w, py = y * h, s = w * 0.045;
  return <G>
    {glow ? <Circle cx={px} cy={py} r={w * 0.13} fill="#FFE08A" opacity={0.35} /> : null}
    <Ellipse cx={px} cy={py + s * 1.2} rx={s * 1.1} ry={s * 0.45} fill="#0003" />
    <Rect x={px - s * 0.7} y={py - s * 0.2} width={s * 1.4} height={s * 1.5} rx={s * 0.5} fill={colour} />
    <Circle cx={px} cy={py - s * 0.75} r={s * 0.62} fill="#E8B48A" />
    <Path d={`M${px - s * 0.62},${py - s * 0.95} Q${px},${py - s * 1.7} ${px + s * 0.62},${py - s * 0.95}`} fill="#2B1B10" />
    <Line x1={px + s * 0.7} y1={py + s * 0.1} x2={px + s * 1.6} y2={py + (far ? s * 0.9 : -s * 0.9)} stroke="#5A5A5A" strokeWidth={s * 0.18} />
    <Ellipse cx={px + s * 1.85} cy={py + (far ? s * 1.25 : -s * 1.25)} rx={s * 0.42} ry={s * 0.55} fill="none" stroke="#333" strokeWidth={s * 0.14} />
  </G>;
}

/** route.params.gameId = a live game with somebody on another phone. Otherwise you play the computer. */
const pick = (game?: string) => (game === 'badminton4' ? BAD_LIVE4 : BAD_LIVE);
export function GameBadminton({ route, navigation }: any = {}) {
  const matchId: string | undefined = route?.params?.gameId; const single: string = matchId ? route?.params?.other || 'Opponent' : 'Computer';
  const on = useConfig(x => gamesOn(x.cfg.features) && x.cfg.features.game_badminton === true);
  const me = useSession(s => s.accounts.find(a => a.id === s.activeId)); const myName = (me as any)?.name || 'You';
  const fit = useBoard(360, 1.55), { W, H } = fit;
  const [s, setS] = useState<Bad>(() => badNew(Math.floor(Math.random() * 1e6)));
  const ease = useComputer('badminton', on && !matchId); const [party, setParty] = useState(false);
  const fresh = (doubles: boolean) => { const seed = Math.floor(Math.random() * 1e6); const n = doubles ? badDoubles(seed) : badNew(seed); cur.current = n; setS(n); };
  const cur = useRef(s); cur.current = s; const dir = useRef({ move: 0, fwd: 0 }); const raf = useRef<number | null>(null); const last = useRef(Date.now());
  const live = useLiveGame<Bad>(matchId, on, navigation, pick, cur, setS, () => setParty(true)); const playing = !matchId || live.playing; const put = useRef(live.put); put.current = live.put;
  useEffect(() => {
    if (!on || !playing) return;
    const tick = () => { const now = Date.now(); const dt = Math.min(0.05, (now - last.current) / 1000); last.current = now; if (!matchId) cur.current.ease = ease.current;
      const n = step(cur.current, dt, dir.current.move, dir.current.fwd); if (n !== cur.current) { put.current(n); if (n.winner === 0) setParty(true); }
      raf.current = requestAnimationFrame(tick); };
    raf.current = requestAnimationFrame(tick);
    return () => { if (raf.current != null) cancelAnimationFrame(raf.current); };
  }, [on, playing]);
  const moSmash = useMotion('glow.game_badminton_smash'); const moPoint = useMotion('glow.game_badminton_point'); const moWin = useMotion('glow.game_badminton_win'); const moServe = useMotion('glow.game_badminton_serve');   // R124 game motions (games area, OFF), hooks before the early return
  if (!on) return <Screen><Header title={$t("app.screens.games16.Badminton.title", "Badminton")} /><OffNote text={$t("app.screens.games16.Badminton.this_game_is_turned_off_by_vibeloop", "This game is turned off by LoopVib.")} of={['game_badminton']} /></Screen>;
  const p = shuttle(s); const canHit = reach(s, 0); const serving = myServe(s);
  const shoot = (k: Shot) => { const aim = s.pair ? openX(cur.current, 0) : s.cpu.x < 0.5 ? 0.9 : 0.1; put.current(hit(cur.current, k, aim)); };
  const hold = (m: number, f: number) => ({ onPressIn: () => { dir.current = { move: m, fwd: f }; }, onPressOut: () => { dir.current = { move: 0, fwd: 0 }; } });
  const shz = p ? Math.min(1, p.z / 3.5) : 0;
  const four = fourOf(live.g, me?.id, route?.params?.people, $t("app.screens.games16.Badminton.partner", "Partner"), $t("app.screens.games16.Badminton.opponent", "Opponent"));
  const other = four ? `${four[1].name} & ${four[2].name}` : single, us = four ? `${myName} & ${four[0].name}` : myName;
  const notice = live.notice(four ? $t("app.screens.games16.Badminton.other_side", "The other side") : other);
  if (notice) return <Screen><Header title={$t("app.screens.games16.Badminton.title", "Badminton")} />{matchId && s.winner != null ? <Text style={T.h2}>{`${s.score[0]} : ${s.score[1]}`}</Text> : null}<Text style={T.small}>{notice}</Text>{live.failed ? <Btn small kind="ghost" title={$t("app.screens.games16.match.try_again", "Try again")} onPress={live.load} /> : null}<PlayAgain g={live.g} other={four ? $t("app.screens.games16.Badminton.somebody", "Somebody") : other} navigation={navigation} route={route} /></Screen>;
  return <Screen><Header title={$t("app.screens.games16.Badminton.title", "Badminton")} /><View testID="game-badminton" onLayout={fit.top}>
    {matchId || !navigation ? null : s.pair ? <FindPlayer game="badminton4" key="4" navigation={navigation} /> : <FindPlayer game="badminton" key="2" navigation={navigation} />}
    {!matchId ? <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 8, marginBottom: S.sm }}>
      <Btn small kind={s.pair ? 'ghost' : 'prism'} title={$t("app.screens.games16.Badminton.singles", "Singles")} onPress={() => { if (s.pair) fresh(false); }} />
      <Btn small kind={s.pair ? 'prism' : 'ghost'} title={$t("app.screens.games16.Badminton.doubles", "Doubles")} onPress={() => { if (!s.pair) fresh(true); }} />
    </View> : null}
    {matchId ? <GamePlayers other={other} route={route} four={four} /> : null}
    {matchId && !live.here ? <Text accessibilityRole="alert" style={[T.small, { marginBottom: S.sm }]}>{`${four ? $t("app.screens.games16.Badminton.somebody", "Somebody") : other} isn't answering. The game goes on when they're back.`}</Text> : null}
    <View style={{ flexDirection: 'row', gap: S.sm, marginBottom: S.sm }}>{[[us, 0, '#3E63DD'], [other, 1, '#D7263D']].map(([n, i, col]) =>
      <View key={String(i)} style={{ flex: 1, padding: S.sm, borderRadius: 14, borderWidth: 1, borderColor: C.line, backgroundColor: C.surface, flexDirection: 'row', alignItems: 'center', gap: 8 }}>
        <View style={{ width: 26, height: 26, borderRadius: 13, backgroundColor: col as string }} /><View style={{ flex: 1, minWidth: 0 }}>
          <Text numberOfLines={1} style={{ fontWeight: '700', color: C.ink }}>{n}</Text><Text style={{ fontSize: 22, fontWeight: '800', color: C.ink }}>{s.score[i as 0 | 1]}</Text></View></View>)}</View>
    <View testID="game-badminton-board" onLayout={fit.board} style={{ alignSelf: 'center', borderRadius: 16, overflow: 'hidden' }}>
      <Svg width={W} height={H} viewBox={`0 0 ${W} ${H}`}>
        <Defs><LinearGradient id="ct" x1="0" y1="0" x2="0" y2="1"><Stop offset="0" stopColor={COURT2} /><Stop offset="0.5" stopColor={COURT} /><Stop offset="1" stopColor={COURT2} /></LinearGradient></Defs>
        <Rect width={W} height={H} fill="url(#ct)" />
        <Rect x={2} y={2} width={W - 4} height={H - 4} fill="none" stroke={LINE} strokeWidth={3} />
        {[0.08, 0.92].map(x => <Line key={x} x1={x * W} y1={2} x2={x * W} y2={H - 2} stroke={LINE} strokeWidth={2} />)}
        {[0.06, 0.94, 0.35, 0.65].map(y => <Line key={y} x1={2} y1={y * H} x2={W - 2} y2={y * H} stroke={LINE} strokeWidth={2} />)}
        <Line x1={W / 2} y1={0.06 * H} x2={W / 2} y2={0.35 * H} stroke={LINE} strokeWidth={2} /><Line x1={W / 2} y1={0.65 * H} x2={W / 2} y2={0.94 * H} stroke={LINE} strokeWidth={2} />
        <Rect x={0} y={NET_Y * H - 5} width={W} height={10} fill="#ffffff22" /><Line x1={0} y1={NET_Y * H} x2={W} y2={NET_Y * H} stroke="#FFFFFF" strokeWidth={3} strokeDasharray="4 3" />
        <Player x={s.cpu.x} y={s.cpu.y} w={W} h={H} colour="#D7263D" far />
        {s.pair ? <Player x={s.pair.b.x} y={s.pair.b.y} w={W} h={H} colour="#D7263D" far /> : null}
        {s.pair ? <Player x={s.pair.a.x} y={s.pair.a.y} w={W} h={H} colour="#7C93E8" /> : null}
        <Player x={s.me.x} y={s.me.y} w={W} h={H} colour="#3E63DD" glow={canHit} />
        {p ? <G>
          <Ellipse cx={p.x * W} cy={p.y * H} rx={5} ry={2.5} fill="#0005" />
          <G transform={`translate(${p.x * W},${p.y * H - p.z * H * 0.06}) scale(${1 + shz * 0.6})`}>
            <Path d="M-5,-2 L0,-11 L5,-2 Z" fill="#FFFFFF" stroke="#C8C8C8" strokeWidth={0.8} /><Circle cx={0} cy={0} r={3} fill="#E8E2D0" stroke="#AA9" strokeWidth={0.6} />
          </G>
        </G> : null}
        {matchId ? null : <SText x={W - 8} y={14} fill="#FFFFFFCC" fontSize={10} fontFamily={svgFace() ?? 'sans-serif'} textAnchor="end">{$t("app.screens.games16.Badminton.the_computer_can_mis_aim_slightly_like_a", "The computer can mis-aim slightly, like a person.")}</SText>}
        <SText x={8} y={H - 10} fill="#FFFFFFAA" fontSize={11} fontFamily={svgFace() ?? 'sans-serif'}>{s.last ? `Last: ${s.last}` : ''}</SText>
      </Svg>
    </View>
    <View onLayout={fit.under}>
    <Fx on={moServe && !!s.sh && s.rally === 1} kind="slide" changesOnly trigger={s.sh?.t0}><Fx on={moSmash && s.sh?.kind === 'smash'} kind="wobble" changesOnly trigger={s.sh?.t0}><Fx on={moPoint} kind="pop" changesOnly trigger={s.score[0] + s.score[1]}><Fx on={moWin && s.winner != null} kind="rise" changesOnly trigger={s.winner}><Text style={[T.small, { textAlign: 'center', marginTop: 6 }]}>{s.winner != null ? s.msg : serving ? 'Your serve: Clear (high) or Soft (low).' : canHit ? 'In reach: hit now!' : s.msg || (s.pair && s.sh?.by === 1 && s.sh.to === 1 ? 'Your partner has this one.' : 'Move under the shuttle.')}</Text></Fx></Fx></Fx></Fx>
    {s.winner == null ? <>
      <View style={{ flexDirection: 'row', justifyContent: 'center', gap: 8, marginTop: S.sm }}>
        <Pressable accessibilityRole="button" accessibilityLabel={$t("app.screens.games16.Badminton.move_left", "Move left")} {...hold(-1, 0)} style={pad}><Glyph t="back" style={padT} /></Pressable>
        <Pressable accessibilityRole="button" accessibilityLabel={$t("app.screens.games16.Badminton.move_to_the_net", "Move to the net")} {...hold(0, -1)} style={pad}><Glyph t="up" style={padT} /></Pressable>
        <Pressable accessibilityRole="button" accessibilityLabel={$t("app.screens.games16.Badminton.move_back", "Move back")} {...hold(0, 1)} style={pad}><Glyph t="down" style={padT} /></Pressable>
        <Pressable accessibilityRole="button" accessibilityLabel={$t("app.screens.games16.Badminton.move_right", "Move right")} {...hold(1, 0)} style={pad}><Glyph t="chevron" style={padT} /></Pressable>
      </View>
      <View style={{ flexDirection: 'row', flexWrap: 'wrap', justifyContent: 'center', gap: 6, marginTop: S.sm }}>
        {(['clear', 'drop', 'drive', 'smash'] as Shot[]).map(k => <Btn small key={k} title={k === 'drop' ? 'Soft' : k[0].toUpperCase() + k.slice(1)} kind={canHit || (serving && (k === 'clear' || k === 'drop')) ? 'prism' : 'ghost'} onPress={() => shoot(k)} />)}
      </View>
    </> : matchId ? null : <Ev motionKey="glow.game_shared_rematch" kind="rise"><Btn title={$t("app.screens.games16.Badminton.play_again", "Play again")} onPress={() => fresh(!!s.pair)} style={{ marginTop: S.sm }} /></Ev>}
    </View>
    <GameSound key={live.g?.id} cues={[['hit', s.sh?.t0 ?? 0], ['point', s.score[0] + s.score[1]], ['win', party ? 1 : 0]]} />
    <Celebrate show={party} onDone={() => setParty(false)} />
  </View></Screen>;
}

const pad = { width: 64, height: 52, borderRadius: 14, borderWidth: 1, borderColor: '#D9D3C4', backgroundColor: '#FFFFFF', alignItems: 'center' as const, justifyContent: 'center' as const };
const padT = { fontSize: 22, fontWeight: '800' as const, color: '#22201C' };
