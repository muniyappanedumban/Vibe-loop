import { svgFace } from '../../theme/skylineFonts';
import { Ev } from '../../lib/motionEvent';
import { skyTint } from '../../theme/skylineTheme';
import { OffNote } from '../../components/OffNote';
// R77 first playable: Gilli-Danda (new style, id gillidanda2), side view drawn in code: village ground at dusk, the batter with the danda,
// three fielders, the gilli's flight. Two timing taps (pop, then strike). The meters ARE the game, so they run even with Reduce Motion;
// the flight then lands at once. Switch: chatGames AND game_gillidanda2 (OFF). The old Gilli screen stays (OFF), untouched.
import { t as $t } from '../../lib/config';
import React, { useEffect, useRef, useState } from 'react';
import { View, Text, Pressable, useWindowDimensions } from 'react-native';
import Svg, { Rect, Circle, G, Line, Path, Ellipse, Defs, LinearGradient, Stop, Text as SText } from 'react-native-svg';
import { Screen, Header, Btn } from '../../components/UI';
import { C, T, S } from '../../theme/tokens';
import { useConfig } from '../../lib/config';
import { useSession } from '../../lib/api';
import { gamesOn } from '../../lib/games';
import { useReduceMotion, Celebrate } from '../../lib/motion';
import { hit, meter, matchNew, record, flightAt, FIELDERS, TURNS, type Hit, type Match } from '../../lib/games16/gilli';

const FIELD = 60; // metres shown
function Person({ x, y, s, shirt, bat }: { x: number; y: number; s: number; shirt: string; bat?: number }) {
  return <G transform={`translate(${x},${y}) scale(${s})`}>
    <Ellipse cx={0} cy={0} rx={9} ry={2.5} fill="#0003" /><Line x1={-3} y1={0} x2={-1} y2={-14} stroke="#3A2E22" strokeWidth={3} strokeLinecap="round" /><Line x1={3} y1={0} x2={1} y2={-14} stroke="#3A2E22" strokeWidth={3} strokeLinecap="round" />
    <Path d="M-6,-14 h12 l-1,-14 h-10 z" fill={shirt} /><Circle cx={0} cy={-33} r={5} fill="#8D5A3B" /><Path d="M-5,-35 a5,5 0 0,1 10,0 z" fill="#1F1A17" />
    {bat != null ? <Line x1={4} y1={-24} x2={4 + Math.cos(bat) * 20} y2={-24 + Math.sin(bat) * 20} stroke="#B07A3F" strokeWidth={3} strokeLinecap="round" /> : <Line x1={-5} y1={-24} x2={-10} y2={-30} stroke="#8D5A3B" strokeWidth={2.5} strokeLinecap="round" />}
  </G>;
}
function Bar({ v, label, good }: { v: number; label: string; good: (v: number) => boolean }) {
  return <View style={{ marginVertical: 4 }}><Text style={T.small}>{label}</Text><View style={{ height: 14, borderRadius: 7, backgroundColor: C.surface, borderWidth: 1, borderColor: C.line, overflow: 'hidden' }}>
    <View style={{ position: 'absolute', left: '40%', width: '20%', top: 0, bottom: 0, backgroundColor: '#E6F6EC' }} /><View style={{ width: `${Math.round(v * 100)}%`, height: '100%', backgroundColor: good(v) ? '#30A46C' : '#F5A524' }} /></View></View>;
}

export function GameGilliDanda() {
  const on = useConfig(x => gamesOn(x.cfg.features) && x.cfg.features.game_gillidanda2 === true);
  const me = useSession(s => s.accounts.find(a => a.id === s.activeId)); const names = [(me as any)?.name || 'You', 'Friend'];
  const { width } = useWindowDimensions(); const W = Math.min(width - 32, 420), H = 220; const mx = (W - 40) / FIELD, ground = H - 34;
  const [m, setM] = useState<Match>(matchNew); const [phase, setPhase] = useState<'ready' | 'pop' | 'swing' | 'fly'>('ready'); const [t, setT] = useState(0); const [pop, setPop] = useState(0);
  const [fly, setFly] = useState<{ h: Hit; at: number } | null>(null); const [party, setParty] = useState(false);
  const rm = useReduceMotion(); const raf = useRef<number | null>(null); const t0 = useRef(0);
  useEffect(() => { if (phase !== 'pop' && phase !== 'swing' && phase !== 'fly') return; t0.current = Date.now();
    const loop = () => { setT(Date.now() - t0.current); raf.current = requestAnimationFrame(loop); }; raf.current = requestAnimationFrame(loop);
    return () => { if (raf.current != null) cancelAnimationFrame(raf.current); }; }, [phase]);
  useEffect(() => { if (phase === 'fly' && fly && t / 1000 >= fly.h.flight) { const n = record(m, fly.h); setM(n); setPhase('ready'); if (n.over) setParty(true); } }, [t, phase]);
  if (!on) return <Screen><Header title={$t("app.screens.games16.GilliDanda.title", "Gilli Danda")} /><OffNote text={$t("app.screens.games16.GilliDanda.this_game_is_turned_off_by_vibeloop", "This game is turned off by LoopVib.")} of={['chatGames', 'game_gillidanda2']} /></Screen>;
  const v = meter(t);
  const tap = () => {
    if (m.over) return;
    if (phase === 'ready') return setPhase('pop');
    if (phase === 'pop') { setPop(v); return setPhase('swing'); }
    if (phase === 'swing') { const h = hit(pop, v); if (h.out && h.why !== 'caught') { setM(record(m, h)); setPhase('ready'); return; }
      if (rm) { const n = record(m, h); setM(n); setFly({ h, at: 0 }); setPhase('ready'); if (n.over) setParty(true); return; }
      setFly({ h, at: Date.now() }); setPhase('fly'); }
  };
  const p = fly ? flightAt(fly.h, phase === 'fly' ? Math.min(fly.h.flight, t / 1000) : fly.h.flight) : null;
  const gx = (x: number) => 30 + x * mx, gy = (y: number) => ground - y * mx;
  const last = m.last; const word = !last ? 'Tap to start: first tap pops the gilli, second tap strikes it.' : last.why === 'no-pop' ? 'The gilli barely rose: out.' : last.why === 'missed' ? 'Swing and a miss: out.' : last.why === 'caught' ? `Caught by fielder ${last.catcher! + 1}: out.` : `${Math.round(last.range)} m!`;
  return <Screen><Header title={$t("app.screens.games16.GilliDanda.title", "Gilli Danda")} /><View testID="game-gillidanda">
    <View style={{ flexDirection: 'row', gap: S.sm, marginBottom: S.sm }}>{names.map((n, i) => <View key={i} style={{ flex: 1, padding: S.sm, borderRadius: 14, borderWidth: m.turn === i ? 2 : 1, borderColor: m.turn === i ? '#30A46C' : C.line, backgroundColor: m.turn === i ? skyTint('#E6F6EC') : C.surface }}>
      <Text numberOfLines={1} style={{ fontWeight: '700', color: C.ink }}>{n}</Text><Text style={T.small}>{m.scores[i]} m{m.turn === i && !m.over ? ` · strike ${m.strike + 1} of ${TURNS}` : ''}</Text></View>)}</View>
    <Pressable testID="game-gillidanda-board" accessibilityRole="button" accessibilityLabel={phase === 'pop' ? 'Pop the gilli' : phase === 'swing' ? 'Strike' : 'Start'} onPress={tap} style={{ alignSelf: 'center', borderRadius: 16, overflow: 'hidden' }}>
      <Svg width={W} height={H}>
        <Defs><LinearGradient id="sky" x1="0" y1="0" x2="0" y2="1"><Stop offset="0" stopColor="#FF9E6B" /><Stop offset="1" stopColor="#FFE0B5" /></LinearGradient>
          <LinearGradient id="gr" x1="0" y1="0" x2="0" y2="1"><Stop offset="0" stopColor="#8BC34A" /><Stop offset="1" stopColor="#5E9C36" /></LinearGradient></Defs>
        <Rect width={W} height={H} fill="url(#sky)" /><Circle cx={W - 60} cy={60} r={26} fill="#FFF1C1" opacity={0.9} />
        <Path d={`M0,${ground - 30} q${W * 0.2},-30 ${W * 0.4},-6 t${W * 0.6},-10 v40 h-${W} z`} fill="#C9A26B" opacity={0.6} />
        {[0.15, 0.55, 0.85].map((f, i) => <G key={i}><Rect x={W * f} y={ground - 46} width={6} height={20} fill="#6B4A2B" /><Circle cx={W * f + 3} cy={ground - 52} r={16} fill="#4E8B3A" /></G>)}
        <Rect y={ground} width={W} height={H - ground} fill="url(#gr)" />
        {[10, 20, 30, 40, 50].map(d => <G key={d}><Line x1={gx(d)} y1={ground + 2} x2={gx(d)} y2={ground + 8} stroke="#fff" strokeWidth={1} opacity={0.7} /><SText fontFamily={svgFace() ?? 'sans-serif'} x={gx(d) - 6} y={ground + 20} fontSize={11} fill="#fff">{d}m</SText></G>)}
        <Ellipse cx={gx(0)} cy={ground + 2} rx={8} ry={2.5} fill="#5A3A1E" />
        <Person x={gx(0) - 6} y={ground} s={1.4} shirt={m.turn ? '#E5484D' : '#3E63DD'} bat={phase === 'swing' ? -0.4 - v * 1.6 : phase === 'fly' ? 0.6 : -0.3} />
        {FIELDERS.map((f, i) => { const runTo = fly && fly.h.why === 'caught' && fly.h.catcher === i ? f + (fly.h.range - f) * Math.min(1, phase === 'fly' ? t / 1000 / fly.h.flight : 1) : f;   // the catcher runs under it
          return <Person key={i} x={gx(runTo)} y={ground} s={1.1} shirt={last?.why === 'caught' && last.catcher === i ? '#F5B400' : '#7C5CBF'} />; })}
        {phase === 'pop' || phase === 'swing' ? <Line x1={gx(0) - 2} y1={ground - 4 - (phase === 'pop' ? v : pop) * 26} x2={gx(0) + 10} y2={ground - 6 - (phase === 'pop' ? v : pop) * 26} stroke="#B07A3F" strokeWidth={3} strokeLinecap="round" />
          : p ? <G><Ellipse cx={gx(p.x)} cy={ground + 1} rx={4} ry={1.5} fill="#0003" /><Line x1={gx(p.x) - 5} y1={gy(p.y) - 3} x2={gx(p.x) + 5} y2={gy(p.y) - 5} stroke="#B07A3F" strokeWidth={3} strokeLinecap="round" /></G>
          : <Line x1={gx(0) - 2} y1={ground - 3} x2={gx(0) + 10} y2={ground - 5} stroke="#B07A3F" strokeWidth={3} strokeLinecap="round" />}
      </Svg>
    </Pressable>
    {phase === 'pop' ? <Bar v={v} label={$t("app.screens.games16.GilliDanda.pop_tap_when_the_bar_is_high", "Pop: tap when the bar is high")} good={x => x > 0.7} /> : phase === 'swing' ? <Bar v={v} label={$t("app.screens.games16.GilliDanda.strike_tap_in_the_green_middle", "Strike: tap in the green middle")} good={x => Math.abs(x - 0.5) < 0.1} /> : null}
    <Text style={[T.body, { textAlign: 'center', marginTop: S.sm, fontWeight: '700' }]}>{m.over ? `${m.scores[0] === m.scores[1] ? 'A tie' : `${names[m.scores[0] > m.scores[1] ? 0 : 1]} wins`} · ${m.scores[0]} – ${m.scores[1]} m` : word}</Text>
    {!m.over ? <Btn title={phase === 'ready' ? `${names[m.turn]}: ready` : phase === 'pop' ? 'Pop!' : phase === 'swing' ? 'Strike!' : '…'} disabled={phase === 'fly'} onPress={tap} style={{ marginTop: S.sm }} />
      : <Ev motionKey="glow.game_shared_rematch" kind="rise"><Btn kind="ghost" title={$t("app.screens.games16.GilliDanda.play_again", "Play again")} onPress={() => { setM(matchNew()); setFly(null); setParty(false); }} style={{ marginTop: S.sm }} /></Ev>}
    <Celebrate show={party} onDone={() => setParty(false)} />
  </View></Screen>;
}
