// R77 first playable: Carrom, drawn in code (wooden board, corner pockets with nets, base lines, centre rose; real physics from lib/games16/carrom).
// Pass-the-phone for 2. Place the striker, aim, set power, shoot. Reduce Motion: the shot is worked out at once. Switch: chatGames AND game_carrom (OFF).
import { Icon } from '../../components/Icon';
import { t as $t } from '../../lib/config';
import React, { useEffect, useRef, useState } from 'react';
import { View, Text, Pressable, useWindowDimensions, PanResponder } from 'react-native';
import Svg, { Rect, Circle, G, Line, Path, Defs, RadialGradient, LinearGradient, Stop } from 'react-native-svg';
import { Screen, Btn, Chip } from '../../components/UI';
import { C, T, S } from '../../theme/tokens';
import { useConfig } from '../../lib/config';
import { useSession } from '../../lib/api';
import { gamesOn } from '../../lib/games';
import { useReduceMotion, Celebrate, Fx, useMotion } from '../../lib/motion';
import { carromNew, placeStriker, shoot, step, settle, moving, playOut, BASE, WALL, POCKET, type Carrom, type Disc } from '../../lib/games16/carrom';

const WOOD = '#E9C48A', WOOD2 = '#D9A75F', FRAME = '#6B3E1F';
const FILL: Record<Disc['kind'], string> = { white: '#FFF8EC', black: '#2B2B2B', queen: '#D7263D', striker: '#3E63DD' };

export function GameCarrom() {
  const on = useConfig(x => gamesOn(x.cfg.features) && x.cfg.features.game_carrom === true);
  const me = useSession(s => s.accounts.find(a => a.id === s.activeId)); const names = [(me as any)?.name || 'You', 'Friend'];
  const { width } = useWindowDimensions(); const size = Math.min(width - 32, 380);
  const [s, setS] = useState<Carrom>(carromNew); const [angle, setAngle] = useState(-Math.PI / 2); const [power, setPower] = useState(0.6); const [party, setParty] = useState(false);
  const rm = useReduceMotion(); const raf = useRef<number | null>(null); const fell = useRef<Disc[]>([]); const cur = useRef(s); cur.current = s;
  useEffect(() => () => { if (raf.current != null) cancelAnimationFrame(raf.current); }, []);
  useEffect(() => { setAngle(s.turn ? Math.PI / 2 : -Math.PI / 2); }, [s.turn]);   // each player aims away from their own line
  const striker = s.discs.find(d => d.kind === 'striker')!; const busy = moving(s);
  const pan = useRef(PanResponder.create({ onStartShouldSetPanResponder: () => !moving(cur.current), onMoveShouldSetPanResponder: () => !moving(cur.current),
    onPanResponderMove: (_e, g) => { const st = cur.current.discs.find(d => d.kind === 'striker')!; const tx = st.x * size - g.dx, ty = st.y * size - g.dy;   // pull back like a sling: aim is opposite the drag
      const a = Math.atan2(ty - st.y * size, tx - st.x * size); if (Number.isFinite(a) && Math.hypot(g.dx, g.dy) > 8) { setAngle(a); setPower(Math.min(1, Math.hypot(g.dx, g.dy) / (size * 0.35))); } } })).current;
  const moPocket = useMotion('glow.game_carrom_coin_pocket'); const moQueen = useMotion('glow.game_carrom_queen_cover'); const moFoul = useMotion('glow.game_carrom_foul'); const moTurn = useMotion('glow.game_carrom_turn_change'); const moWin = useMotion('glow.game_carrom_win');   // R124 game motions (games area, OFF), hooks before the early return
  if (!on) return <Screen><Text style={T.small}>{$t("app.screens.games16.Carrom.this_game_is_turned_off_by_vibeloop", "This game is turned off by VibeLoop.")}</Text></Screen>;
  const fire = () => {
    const shot = shoot(s, angle, power); if (shot === s) return;
    if (rm) { const end = playOut(shot); setS(end); if (end.winner != null) setParty(true); return; }
    fell.current = []; let last = Date.now(); let st = shot; setS(st);
    const tick = () => { const now = Date.now(); let dt = Math.min(0.05, (now - last) / 1000); last = now;
      while (dt > 0) { const h = Math.min(dt, 1 / 120); const r = step(st, h); st = r.s; fell.current.push(...r.fell); dt -= h; }
      if (moving(st)) { setS(st); raf.current = requestAnimationFrame(tick); } else { const end = settle(st, fell.current); setS(end); if (end.winner != null) setParty(true); } };
    raf.current = requestAnimationFrame(tick);
  };
  const L = size; const aimLen = 0.12 + power * 0.25;
  return <Screen><View testID="game-carrom">
    <View style={{ flexDirection: 'row', gap: S.sm, marginBottom: S.sm }}>{names.map((n, i) => <View key={i} style={{ flex: 1, padding: S.sm, borderRadius: 14, borderWidth: s.turn === i ? 2 : 1, borderColor: s.turn === i ? '#D9A75F' : C.line, backgroundColor: s.turn === i ? '#FFF3DC' : C.surface, flexDirection: 'row', alignItems: 'center', gap: 8 }}>
      <View style={{ width: 26, height: 26, borderRadius: 13, backgroundColor: FILL[i ? 'black' : 'white'], borderWidth: 2, borderColor: '#999' }} /><View style={{ flex: 1, minWidth: 0 }}><Text accessibilityLabel={s.queenBy === i ? `${n}, has the queen` : n} numberOfLines={1} style={{ fontWeight: '700', color: C.ink }}>{n}</Text><Text style={T.small}>{s.score[i]} {$t("app.screens.games16.Carrom.of_9", "of 9")}{s.queenBy === i ? <> · <Icon name="star" size={12} color="#B7791F" /></> : null}</Text></View></View>)}</View>
    <View testID="game-carrom-board" style={{ alignSelf: 'center', borderRadius: 18, overflow: 'hidden' }} {...pan.panHandlers}>
      <Svg width={L} height={L} viewBox="0 0 1 1">
        <Defs><RadialGradient id="wd" cx="0.5" cy="0.5" r="0.7"><Stop offset="0" stopColor={WOOD} /><Stop offset="1" stopColor={WOOD2} /></RadialGradient>
          <LinearGradient id="fr" x1="0" y1="0" x2="1" y2="1"><Stop offset="0" stopColor="#8A5530" /><Stop offset="1" stopColor={FRAME} /></LinearGradient></Defs>
        <Rect width={1} height={1} fill="url(#fr)" /><Rect x={WALL} y={WALL} width={1 - 2 * WALL} height={1 - 2 * WALL} fill="url(#wd)" />
        {[[WALL, WALL], [1 - WALL, WALL], [WALL, 1 - WALL], [1 - WALL, 1 - WALL]].map(([x, y], i) => <G key={i}><Circle cx={x} cy={y} r={POCKET} fill="#1B1B1B" /><Circle cx={x} cy={y} r={POCKET * 0.7} fill="none" stroke="#444" strokeWidth={0.004} strokeDasharray="0.01 0.008" /></G>)}
        {[BASE[0], BASE[1]].map((y, i) => <G key={`b${i}`}><Line x1={0.2} y1={y - 0.035} x2={0.8} y2={y - 0.035} stroke="#7A4A22" strokeWidth={0.004} /><Line x1={0.2} y1={y + 0.035} x2={0.8} y2={y + 0.035} stroke="#7A4A22" strokeWidth={0.004} />
          <Circle cx={0.2} cy={y} r={0.035} fill="#C0392B" opacity={0.85} /><Circle cx={0.8} cy={y} r={0.035} fill="#C0392B" opacity={0.85} /></G>)}
        {[0.14, 0.86].map((x, i) => <G key={`s${i}`}><Line x1={x - 0.035} y1={0.2} x2={x - 0.035} y2={0.8} stroke="#7A4A22" strokeWidth={0.004} /><Line x1={x + 0.035} y1={0.2} x2={x + 0.035} y2={0.8} stroke="#7A4A22" strokeWidth={0.004} /></G>)}
        <Circle cx={0.5} cy={0.5} r={0.16} fill="none" stroke="#7A4A22" strokeWidth={0.004} /><Circle cx={0.5} cy={0.5} r={0.04} fill="none" stroke="#C0392B" strokeWidth={0.005} />
        {Array.from({ length: 8 }, (_, i) => { const a = (Math.PI / 4) * i; return <Path key={`p${i}`} d={`M0.5,0.5 Q${0.5 + Math.cos(a + 0.3) * 0.08},${0.5 + Math.sin(a + 0.3) * 0.08} ${0.5 + Math.cos(a) * 0.15},${0.5 + Math.sin(a) * 0.15} Q${0.5 + Math.cos(a - 0.3) * 0.08},${0.5 + Math.sin(a - 0.3) * 0.08} 0.5,0.5`} fill="#C0392B" opacity={0.18} />; })}
        {!busy && s.winner == null ? <Line x1={striker.x} y1={striker.y} x2={striker.x + Math.cos(angle) * aimLen} y2={striker.y + Math.sin(angle) * aimLen} stroke="#fff" strokeWidth={0.006} strokeDasharray="0.015 0.01" /> : null}
        {s.discs.filter(d => !d.in).map(d => <G key={d.id}><Circle cx={d.x + 0.004} cy={d.y + 0.006} r={d.r} fill="#0004" /><Circle cx={d.x} cy={d.y} r={d.r} fill={FILL[d.kind]} stroke={d.kind === 'white' ? '#C9B48F' : '#0006'} strokeWidth={0.003} />
          <Circle cx={d.x} cy={d.y} r={d.r * 0.62} fill="none" stroke={d.kind === 'black' ? '#555' : d.kind === 'white' ? '#D8C39C' : '#ffffff88'} strokeWidth={0.003} />{d.kind === 'striker' ? <Circle cx={d.x} cy={d.y} r={d.r * 0.25} fill="#fff" opacity={0.8} /> : null}</G>)}
      </Svg>
    </View>
    <Fx on={moPocket} kind="pop" changesOnly trigger={s.score[0] + s.score[1]}><Fx on={moQueen && s.queenBy != null} kind="stamp" changesOnly trigger={s.queenBy}><Fx on={moFoul} kind="wobble" changesOnly trigger={s.fouls[0] + s.fouls[1]}><Fx on={moTurn} kind="slide" changesOnly trigger={s.turn}><Fx on={moWin && s.winner != null} kind="rise" changesOnly trigger={s.winner}><Text style={[T.small, { textAlign: 'center', marginTop: 6 }]}>{s.winner != null ? `${names[s.winner]} wins!` : busy ? '…' : s.msg || `${names[s.turn]}: drag back from the board to aim, or use the buttons.`}</Text></Fx></Fx></Fx></Fx></Fx>
    {!busy && s.winner == null ? <>
      <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 6, justifyContent: 'center', marginTop: S.sm }}>
        <Chip label="◀ Move" onPress={() => setS(placeStriker(s, striker.x - 0.05))} /><Chip label={$t("app.screens.games16.Carrom.move", "Move ▶")} onPress={() => setS(placeStriker(s, striker.x + 0.05))} />
        <Chip label="↺ Aim" onPress={() => setAngle(a => a - 0.08)} /><Chip label={$t("app.screens.games16.Carrom.aim", "Aim ↻")} onPress={() => setAngle(a => a + 0.08)} />
      </View>
      <View style={{ flexDirection: 'row', gap: 6, justifyContent: 'center', marginTop: S.sm }}>{[0.3, 0.6, 0.9].map(p => <Chip key={p} label={p < 0.5 ? 'Soft' : p < 0.8 ? 'Medium' : 'Hard'} active={Math.abs(power - p) < 0.15} onPress={() => setPower(p)} />)}</View>
      <Btn title={$t("app.screens.games16.Carrom.shoot", "Shoot")} onPress={fire} style={{ marginTop: S.sm }} />
    </> : null}
    {s.winner != null ? <Btn kind="ghost" title={$t("app.screens.games16.Carrom.play_again", "Play again")} onPress={() => { setS(carromNew()); setParty(false); }} style={{ marginTop: S.md }} /> : null}
    <Celebrate show={party} emoji={['👑', '🎉', '✨']} onDone={() => setParty(false)} />
  </View></Screen>;
}
