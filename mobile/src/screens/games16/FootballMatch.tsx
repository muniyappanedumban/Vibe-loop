import { svgFace } from '../../theme/skylineFonts';
import { Ev } from '../../lib/motionEvent';
import { OffNote } from '../../components/OffNote';
// R77 Football match: 5-a-side on a floodlit pitch drawn in code (react-native-svg). Steer with the stick; Pass and Shoot with the ball, Tackle and
// Switch without it. Formation and plan can be changed at any time. Against the computer (always its best), two people on one phone (a half each),
// or two phones. Rules: lib/games16/footballMatch. The moving players ARE the game, so they move with Reduce Motion too; the celebrations don't.
// Switch: chatGames AND game_footballmatch (OFF). The penalty shoot-out is Football.tsx.
import { t as $t } from '../../lib/config';
import React, { useEffect, useMemo, useRef, useState } from 'react';
import { PanResponder, Text, useWindowDimensions, View } from 'react-native';
import Svg, { Circle, Defs, Ellipse, G, Line, LinearGradient, Path, Rect, Stop, Text as SText } from 'react-native-svg';
import { Btn, Chip, Header, Screen } from '../../components/UI';
import { FindPlayer } from '../../components/FindPlayer';
import { GamePlayers } from '../../components/GamePlayers';
import { GameSound } from '../../components/GameSound';
import { PlayAgain } from '../../components/PlayAgain';
import { C, S, T } from '../../theme/tokens';
import { useConfig } from '../../lib/config';
import { useSession } from '../../lib/api';
import { gamesOn } from '../../lib/games';
import { Celebrate, Fx, useMotion } from '../../lib/motion';
import { useLiveGame, useServerPlay } from '../../lib/useGameLink';
import { act, fmGlide, fmNew, fmSee, fmSteer, FM_LIVE, FORMS, GOAL, HALF, L, PLANS, ready, step, type Act, type FM, type Form, type Plan } from '../../lib/games16/footballMatch';

const KIT = ['#2F5FE0', '#D7263D'], KEEPER = ['#F5B400', '#25A36F'], SKIN = ['#8D5A3B', '#C68A5E', '#A9714B', '#E0AC83', '#6F452C'], HAIR = ['#1D130C', '#2B1B10', '#111111'];
const fresh = (mode: 'solo' | 'pass', form: Form, plan: Plan): FM => ({ ...fmNew(form, plan, mode, Math.floor(Math.random() * 1e6)), wait: true, msg: '' });
const PLAN_NAME = (p: Plan) => (p === 'press' ? $t("app.screens.games16.FootballMatch.press", "Press high") : p === 'back' ? $t("app.screens.games16.FootballMatch.back", "Stay back") : $t("app.screens.games16.FootballMatch.balanced", "Balanced"));

/** One player, seen from above and behind: shadow, running legs, kit with a number, head. */
function Figure({ s, i, w, name }: { s: FM; i: number; w: number; name?: string }) {
  const p = s.pl[i], r = s.run[i], team = i < 5 ? 0 : 1, k = w * 0.026, kit = i % 5 ? KIT[team] : KEEPER[team], speed = Math.hypot(r.x, r.y), leg = speed > 0.02 ? Math.sin(s.t * 16 + i) * k * 0.8 : 0;
  const down = s.down[i] > s.t + 0.31, lean = down ? 78 : Math.max(-14, Math.min(14, r.x * 45));
  return <G transform={`translate(${p.x * w},${p.y * w})`}>
    {i === s.me ? <Ellipse cx={0} cy={k * 1.5} rx={k * 1.9} ry={k * 0.95} fill="none" stroke="#FFE08A" strokeWidth={2.2} /> : null}
    <Ellipse cx={k * 0.4} cy={k * 1.6} rx={k * 1.3} ry={k * 0.5} fill="#0005" />
    <G transform={`rotate(${lean})`}>
      <Line x1={-k * 0.4} y1={k * 0.5} x2={-k * 0.5} y2={k * 1.5 + leg * 0.6} stroke="#F4F6FB" strokeWidth={k * 0.42} strokeLinecap="round" />
      <Line x1={k * 0.4} y1={k * 0.5} x2={k * 0.5} y2={k * 1.5 - leg * 0.6} stroke="#F4F6FB" strokeWidth={k * 0.42} strokeLinecap="round" />
      <Line x1={-k * 0.8} y1={-k * 0.7} x2={-k * 1.25} y2={k * 0.1 - leg * 0.5} stroke={SKIN[i % 5]} strokeWidth={k * 0.34} strokeLinecap="round" />
      <Line x1={k * 0.8} y1={-k * 0.7} x2={k * 1.25} y2={k * 0.1 + leg * 0.5} stroke={SKIN[i % 5]} strokeWidth={k * 0.34} strokeLinecap="round" />
      <Path d={`M${-k * 0.9},${-k} h${k * 1.8} l${-k * 0.2},${k * 1.75} h${-k * 1.4} z`} fill={kit} stroke="#0003" strokeWidth={0.6} />
      <SText x={0} y={k * 0.25} fill="#FFFFFF" fontSize={k * 1.05} fontWeight="800" fontFamily={svgFace() ?? 'sans-serif'} textAnchor="middle">{(i % 5) + 1}</SText>
      <Circle cx={0} cy={-k * 1.55} r={k * 0.62} fill={SKIN[(i * 3) % 5]} /><Path d={`M${-k * 0.63},${-k * 1.6} a${k * 0.63},${k * 0.63} 0 0 1 ${k * 1.26},0 q${-k * 0.63},${-k * 0.35} ${-k * 1.26},0`} fill={HAIR[i % 3]} />
    </G>
    {name ? <SText x={0} y={-k * 2.6} fill="#FFFFFF" fontSize={11} fontWeight="700" fontFamily={svgFace() ?? 'sans-serif'} textAnchor="middle">{name}</SText> : null}
  </G>;
}

function Pitch({ w }: { w: number }) {
  const h = w * L, g0 = GOAL[0] * w, gw = (GOAL[1] - GOAL[0]) * w, stripes = 10;
  return <G>
    <Defs><LinearGradient id="fm-grass" x1="0" y1="0" x2="0" y2="1"><Stop offset="0" stopColor="#2B8A3A" /><Stop offset="1" stopColor="#3FA64E" /></LinearGradient></Defs>
    <Rect x={-12} y={-20} width={w + 24} height={h + 40} fill="#16324A" /><Rect width={w} height={h} fill="url(#fm-grass)" />
    {Array.from({ length: stripes / 2 }, (_, i) => <Rect key={i} y={(i * 2 * h) / stripes} width={w} height={h / stripes} fill="#FFFFFF" opacity={0.05} />)}
    <Rect x={1.5} y={1.5} width={w - 3} height={h - 3} fill="none" stroke="#FFFFFF" strokeWidth={2} opacity={0.9} />
    <Line x1={0} y1={h / 2} x2={w} y2={h / 2} stroke="#FFFFFF" strokeWidth={2} opacity={0.8} /><Circle cx={w / 2} cy={h / 2} r={w * 0.13} fill="none" stroke="#FFFFFF" strokeWidth={2} opacity={0.8} /><Circle cx={w / 2} cy={h / 2} r={3} fill="#FFFFFF" />
    {[0, 1].map(e => <G key={e} transform={e ? `translate(0,${h}) scale(1,-1)` : undefined}>
      <Path d={`M${w * 0.24},0 v${w * 0.2} h${w * 0.52} v${-w * 0.2}`} fill="none" stroke="#FFFFFF" strokeWidth={2} opacity={0.8} />
      <Rect x={g0} y={-15} width={gw} height={15} fill="#FFFFFF" opacity={0.16} />
      {Array.from({ length: 11 }, (_, i) => <Line key={i} x1={g0 + (gw * i) / 10} y1={-15} x2={g0 + (gw * i) / 10} y2={0} stroke="#FFFFFF" strokeWidth={0.6} opacity={0.6} />)}
      <Path d={`M${g0},2 V-15 H${g0 + gw} V2`} fill="none" stroke="#FFFFFF" strokeWidth={3.5} strokeLinejoin="round" />
    </G>)}
  </G>;
}

/** A thumb stick. Screen readers get four actions that steer for a moment. */
function Stick({ dir }: { dir: React.MutableRefObject<{ x: number; y: number }> }) {
  const [at, setAt] = useState({ x: 0, y: 0 }); const R = 46; const from = useRef({ id: 0 as string | number, x: 0, y: 0 }); const timer = useRef<ReturnType<typeof setTimeout> | null>(null);
  const set = (x: number, y: number) => { const d = Math.hypot(x, y), k = d > R ? R / d : 1; setAt({ x: x * k, y: y * k }); dir.current = d < 8 ? { x: 0, y: 0 } : { x: (x * k) / R, y: (y * k) / R }; };
  const put = useRef(set); put.current = set;
  const pan = useMemo(() => PanResponder.create({ onStartShouldSetPanResponder: () => true, onMoveShouldSetPanResponder: () => true, onPanResponderTerminationRequest: () => false,
    onPanResponderGrant: e => { const n = e.nativeEvent; from.current = { id: n.identifier, x: n.pageX, y: n.pageY }; },
    onPanResponderMove: e => { const n = e.nativeEvent, f = from.current, p = n.touches?.length > 1 ? n.touches.find(x => x.identifier === f.id) : n; if (p) put.current(p.pageX - f.x, p.pageY - f.y); },   // only the thumb that started here
    onPanResponderRelease: () => put.current(0, 0), onPanResponderTerminate: () => put.current(0, 0) }), []);
  useEffect(() => () => { if (timer.current) clearTimeout(timer.current); }, []);
  const way: Record<string, [number, number]> = { up: [0, -R], down: [0, R], left: [-R, 0], right: [R, 0] };
  const label: Record<string, string> = { up: $t("app.screens.games16.FootballMatch.up", "Run forward"), down: $t("app.screens.games16.FootballMatch.down", "Run back"), left: $t("app.screens.games16.FootballMatch.left", "Run left"), right: $t("app.screens.games16.FootballMatch.right", "Run right") };
  return <View {...pan.panHandlers} testID="game-footballmatch-stick" accessible accessibilityRole="adjustable" accessibilityLabel={$t("app.screens.games16.FootballMatch.stick", "Steer your player")}
    accessibilityActions={Object.keys(way).map(name => ({ name, label: label[name] }))} onAccessibilityAction={e => { const v = way[e.nativeEvent.actionName]; if (!v) return; put.current(...v); if (timer.current) clearTimeout(timer.current); timer.current = setTimeout(() => put.current(0, 0), 700); }}
    style={[{ width: 124, height: 124, borderRadius: 62, backgroundColor: C.surface, borderWidth: 2, borderColor: C.line, alignItems: 'center', justifyContent: 'center' }, { touchAction: 'none', userSelect: 'none' } as any]}>
    <View pointerEvents="none" style={{ width: 56, height: 56, borderRadius: 28, backgroundColor: KIT[0], transform: [{ translateX: at.x }, { translateY: at.y }] }} />
  </View>;
}

/** Works while the other thumb holds the stick: React Native gives the press itself to one control at a time, but every touch start arrives. */
function Kick({ title, kind, onPress }: { title: string; kind: 'prism' | 'ghost'; onPress: () => void }) {
  const touched = useRef(0);
  return <View onTouchStart={() => { touched.current = Date.now(); onPress(); }} style={{ userSelect: 'none' } as any}><Btn title={title} kind={kind} onPress={() => { if (Date.now() - touched.current > 1200) onPress(); }} /></View>;
}

/** route.params.gameId = a live match with somebody on another phone. */
export function GameFootballMatch({ route, navigation }: any = {}) {
  const matchId: string | undefined = route?.params?.gameId; const other: string = route?.params?.other || 'Opponent';
  const on = useConfig(x => gamesOn(x.cfg.features) && x.cfg.features.game_footballmatch === true);
  const me = useSession(s => s.accounts.find(a => a.id === s.activeId)); const myName = (me as any)?.name || 'You';
  const { width, height } = useWindowDimensions(); const W = Math.min(width - 56, (height * 0.5) / L, 380), H = W * L;
  const [s, setS] = useState<FM>(() => fresh('solo', '1-2-1', 'balanced')); const [party, setParty] = useState(false);
  const cur = useRef(s); const dir = useRef({ x: 0, y: 0 }); const drawn = useRef(0);
  const show = (n: FM, now = false) => { const t = Date.now(); if (now || n.winner != null || t - drawn.current > 30) { drawn.current = t; setS(n); } };   // 30 pictures a second are enough for ten players
  const live = useLiveGame<FM>(matchId, on, navigation, FM_LIVE, cur, n => show(n), () => setParty(true)); const playing = !matchId || live.playing; const put = useRef(live.put); put.current = live.put;
  const seat = Math.max(0, live.g?.players.indexOf(me?.id ?? '') ?? 0), server = live.server;
  const tell = useServerPlay(matchId, on && playing && server, seat, (k, a) => fmSteer(cur.current, k, dir.current.x, dir.current.y, a as Act | undefined), v => { const was = cur.current, n = fmSee(was, v, seat); if (n === was) return; cur.current = n; show(n); if (n.winner === 0 && was.winner == null) setParty(true); }, live.load);
  useEffect(() => {
    if (!on || !playing) return; let raf = 0, last = Date.now();
    const tick = () => { const now = Date.now(), dt = Math.min(0.05, (now - last) / 1000); last = now; const was = cur.current, n = (server ? fmGlide : step)(was, dt, dir.current.x, dir.current.y);
      if (n !== was) { put.current(n); if (n.winner === 0 && was.winner == null && n.mode !== 'pass') setParty(true); else if (n.winner != null && n.winner !== 2 && was.winner == null && n.mode === 'pass') setParty(true); }
      raf = requestAnimationFrame(tick); };
    raf = requestAnimationFrame(tick); return () => cancelAnimationFrame(raf);
  }, [on, playing, server]);
  const [passed, setPassed] = useState(0);   // glow.game_football_pass
  const moGoal = useMotion('glow.game_football_goal'); const moWin = useMotion('glow.game_football_win');   // R124 game motions (games area, OFF), hooks before the early return
  const title = <Header title={$t("app.screens.games16.FootballMatch.title", "Football match")} />;
  if (!on) return <Screen>{title}<OffNote text={$t("app.screens.games16.FootballMatch.off", "This game is turned off by LoopVib.")} of={['chatGames', 'game_footballmatch']} /></Screen>;
  const notice = live.notice(other);
  if (notice) return <Screen>{title}<Text style={T.small}>{notice}</Text>{live.failed ? <Btn small kind="ghost" title={$t("app.screens.games16.match.try_again", "Try again")} onPress={live.load} /> : null}<PlayAgain g={live.g} other={other} navigation={navigation} route={route} /></Screen>;
  const friend = $t("app.screens.games16.FootballMatch.friend", "Friend"); const pair = matchId ? [myName, other] : s.mode === 'pass' ? [myName, friend] : [myName, $t("app.screens.games16.FootballMatch.computer", "Computer")]; const names = s.swapped ? [pair[1], pair[0]] : pair;
  const change = (n: FM) => { cur.current = n; show(n, true); }; const press = (a: Act) => { if (server) return tell(a); const n = act(cur.current, a, dir.current.x, dir.current.y); if (n !== cur.current) put.current(n); };
  const again = (mode: 'solo' | 'pass') => { setParty(false); change(fresh(mode, cur.current.form[cur.current.swapped ? 1 : 0], cur.current.plan[cur.current.swapped ? 1 : 0])); };
  const mine = s.has != null && s.has < 5, left = Math.max(0, Math.ceil(HALF - s.clock)), over = s.winner != null;
  const word = over && s.mode === 'pass' && s.winner !== 2 ? `${names[s.winner!]} ${$t("app.screens.games16.FootballMatch.wins", "wins the match!")}` : s.msg;
  const order = Array.from({ length: 10 }, (_, i) => i).sort((a, b) => s.pl[a].y - s.pl[b].y); const fast = Math.hypot(s.v.x, s.v.y), lift = s.has == null ? (s.t < s.air ? 12 : fast > 0.9 ? 5 : 0) : 0, spin = (s.ball.x + s.ball.y) * 900;
  return <Screen><View testID="game-footballmatch">{title}
    {!matchId && navigation ? <FindPlayer game="footballmatch" navigation={navigation} /> : null}
    {matchId ? <GamePlayers other={other} route={route} /> : null}
    {matchId && !live.here ? <Text accessibilityRole="alert" style={[T.small, { marginBottom: S.sm }]}>{`${other} isn't answering. The game goes on when they're back.`}</Text> : null}
    <View style={{ flexDirection: 'row', alignItems: 'center', gap: S.sm, marginBottom: S.sm }}>
      <View style={{ flex: 1, flexDirection: 'row', alignItems: 'center', gap: 6 }}><View style={{ width: 14, height: 14, borderRadius: 7, backgroundColor: KIT[0] }} /><Text numberOfLines={1} style={{ flex: 1, fontWeight: '700', color: C.ink }}>{names[0]}</Text></View>
      <Fx on={moGoal} kind="pop" changesOnly trigger={s.score[0] + s.score[1]}><View style={{ alignItems: 'center' }}><Text accessibilityLabel={`${names[0]} ${s.score[0]}, ${names[1]} ${s.score[1]}`} style={{ fontSize: 24, fontWeight: '800', color: C.ink }}>{`${s.score[0]} – ${s.score[1]}`}</Text>
        <Text style={T.small}>{s.half === 3 ? $t("app.screens.games16.FootballMatch.extra", "Extra time") : `${s.half === 1 ? $t("app.screens.games16.FootballMatch.half1", "1st half") : $t("app.screens.games16.FootballMatch.half2", "2nd half")} ${Math.floor(left / 60)}:${String(left % 60).padStart(2, '0')}`}</Text></View></Fx>
      <View style={{ flex: 1, flexDirection: 'row', alignItems: 'center', gap: 6 }}><Text numberOfLines={1} style={{ flex: 1, fontWeight: '700', color: C.ink, textAlign: 'right' }}>{names[1]}</Text><View style={{ width: 14, height: 14, borderRadius: 7, backgroundColor: KIT[1] }} /></View>
    </View>
    <View testID="game-footballmatch-pitch" style={{ alignSelf: 'center', borderRadius: 16, overflow: 'hidden' }}>
      <Svg width={W + 24} height={H + 40} viewBox={`-12 -20 ${W + 24} ${H + 40}`}>
        <Pitch w={W} />
        {order.map(i => <Figure key={i} s={s} i={i} w={W} name={i === s.me ? names[0].split(' ')[0].slice(0, 10) : undefined} />)}
        <Ellipse cx={s.ball.x * W + 1} cy={s.ball.y * W + W * 0.036} rx={5} ry={2} fill="#0005" />
        <G transform={`translate(${s.ball.x * W},${s.ball.y * W + W * 0.03 - lift}) rotate(${spin % 360})`}><Circle r={W * 0.0155} fill="#FFFFFF" stroke="#333333" strokeWidth={0.7} /><Path d={`M0,${-W * 0.007} l${W * 0.0065},${W * 0.0047} l${-W * 0.0025},${W * 0.0075} h${-W * 0.008} l${-W * 0.0025},${-W * 0.0075} z`} fill="#222222" /></G>
        {s.msg === 'GOAL!' && s.t < s.freeze ? <SText x={W / 2} y={H * 0.42} fill="#FFFFFF" stroke="#0009" strokeWidth={1} fontSize={W * 0.17} fontWeight="900" fontFamily={svgFace() ?? 'sans-serif'} textAnchor="middle">{$t("app.screens.games16.FootballMatch.goal", "GOAL!")}</SText> : null}
      </Svg>
    </View>
    <Fx on={moWin && over} kind="rise" changesOnly trigger={s.winner}><Text accessibilityLiveRegion="polite" style={[T.small, { textAlign: 'center', marginTop: 6, minHeight: 20 }]}>{word || (s.wait ? $t("app.screens.games16.FootballMatch.how", "Score more goals than the other team in two halves.") : mine ? $t("app.screens.games16.FootballMatch.ours", "Your ball.") : $t("app.screens.games16.FootballMatch.theirs", "Win the ball back."))}</Text></Fx>
    {over && !matchId ? <Ev motionKey="glow.game_shared_rematch" kind="rise"><Btn title={$t("app.screens.games16.FootballMatch.again", "Play again")} onPress={() => again(s.mode === 'pass' ? 'pass' : 'solo')} style={{ marginTop: S.sm }} /></Ev> : s.wait ? <View>
      {s.half === 1 ? <><View style={{ flexDirection: 'row', flexWrap: 'wrap', justifyContent: 'center', gap: 8, marginTop: S.sm }}>
        <Chip label={$t("app.screens.games16.FootballMatch.vs", "Play the computer")} active={s.mode === 'solo'} onPress={() => again('solo')} /><Chip label={$t("app.screens.games16.FootballMatch.pass_phone", "Pass the phone")} active={s.mode === 'pass'} onPress={() => again('pass')} /></View>
        {s.mode === 'pass' ? <Text style={[T.small, { textAlign: 'center', marginTop: 6 }]}>{$t("app.screens.games16.FootballMatch.halves", "You each play one half. The computer plays the other team.")}</Text> : null}</> : null}
      <Ev motionKey="glow.game_football_half_time" kind="rise" when={s.half === 2}><Btn title={s.half === 1 ? $t("app.screens.games16.FootballMatch.kick_off", "Kick off") : `${names[0]}: ${$t("app.screens.games16.FootballMatch.start_half", "start the second half")}`} onPress={() => change(ready(cur.current))} style={{ marginTop: S.sm }} /></Ev></View>
      : over ? null : <View style={{ flexDirection: 'row', alignItems: 'center', justifyContent: 'space-around', marginTop: S.sm }}><Stick dir={dir} />
        <View style={{ gap: 10, width: 150 }}>{((mine ? ['shoot', 'pass'] : ['tackle', 'switch']) as Act[]).map((a, n) => <Ev key={n} motionKey="glow.game_football_pass" kind="pop" when={a === 'pass' && passed > 0} trigger={passed}><Kick kind={n ? 'ghost' : 'prism'} onPress={() => { if (a === 'pass') setPassed(x => x + 1); press(a); }}
          title={a === 'shoot' ? $t("app.screens.games16.FootballMatch.shoot", "Shoot") : a === 'pass' ? $t("app.screens.games16.FootballMatch.pass", "Pass") : a === 'tackle' ? $t("app.screens.games16.FootballMatch.tackle", "Tackle") : $t("app.screens.games16.FootballMatch.switch", "Switch player")} /></Ev>)}</View></View>}
    {over ? null : <><Text style={[T.small, { marginTop: S.md }]}>{$t("app.screens.games16.FootballMatch.formation", "Formation, from the back")}</Text>
      <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 8, marginTop: 6 }}>{(Object.keys(FORMS) as Form[]).map(f => <Chip key={f} label={f} active={s.form[0] === f} onPress={() => change({ ...cur.current, form: [f, cur.current.form[1]] })} />)}</View>
      <Text style={[T.small, { marginTop: S.sm }]}>{$t("app.screens.games16.FootballMatch.plan", "Plan")}</Text>
      <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 8, marginTop: 6 }}>{PLANS.map(p => <Chip key={p} label={PLAN_NAME(p)} active={s.plan[0] === p} onPress={() => change({ ...cur.current, plan: [p, cur.current.plan[1]] })} />)}</View></>}
    <GameSound key={live.g?.id} cues={[['hit', s.air], ['point', s.score[0] + s.score[1]], ['win', party ? 1 : 0]]} />
    <Celebrate show={party} onDone={() => setParty(false)} />
  </View></Screen>;
}
