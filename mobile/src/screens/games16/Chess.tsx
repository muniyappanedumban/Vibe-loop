// R77 first playable: Chess, full rules (lib/games16/chess), pass-the-phone. Board and pieces are our own drawings (react-native-svg).
// Tap a piece to see its moves, tap a square to move. Switch: chatGames AND game_chess (OFF).
import { t as $t } from '../../lib/config';
import React, { useState } from 'react';
import { View, Text, Pressable, useWindowDimensions } from 'react-native';
import Svg, { Rect, G, Path, Circle, Text as SText } from 'react-native-svg';
import { Screen, Btn } from '../../components/UI';
import { C, T, S } from '../../theme/tokens';
import { useConfig } from '../../lib/config';
import { useSession } from '../../lib/api';
import { gamesOn } from '../../lib/games';
import { Celebrate } from '../../lib/motion';
import { chessNew, play, status, targets, legal, sq, name, inCheck, type Chess } from '../../lib/games16/chess';

const LIGHT = '#F3E3C3', DARK = '#B5835A', PICK = '#F7D154', HINT = '#2B2D6E';
/** Our own piece outlines in a 100×100 box (base + body + head), filled per side. */
const ART: Record<string, string> = {
  P: 'M30,88 h40 v-8 h-6 l-6,-22 a14,14 0 1,0 -16,0 l-6,22 h-6 z',
  R: 'M26,88 h48 v-8 h-6 v-36 h6 v-18 h-10 v8 h-8 v-8 h-8 v8 h-8 v-8 h-10 v18 h6 v36 h-6 z',
  N: 'M28,88 h46 v-8 h-4 c2,-20 -2,-42 -20,-56 l-4,-8 l-4,10 c-10,4 -18,14 -20,24 l8,4 l10,-6 c-2,10 -10,18 -12,32 h-4 z',
  B: 'M30,88 h40 v-8 h-6 c4,-10 8,-22 0,-36 l-10,10 l-3,-3 l9,-11 c-3,-4 -6,-6 -10,-8 a6,6 0 1,0 -0,0 c-14,8 -18,26 -12,40 l2,8 h-6 z',
  Q: 'M24,88 h52 v-8 h-6 l8,-44 l-14,16 l-6,-26 l-8,24 l-8,-24 l-6,26 l-14,-16 l8,44 h-6 z',
  K: 'M26,88 h48 v-8 h-6 l6,-34 c-6,-6 -14,-8 -20,-8 v-8 h8 v-6 h-8 v-8 h-6 v8 h-8 v6 h8 v8 c-6,0 -14,2 -20,8 l6,34 h-6 z',
};
function Piece({ p, x, y, u }: { p: string; x: number; y: number; u: number }) {
  const w = p === p.toUpperCase(); const k = u / 100;
  return <G transform={`translate(${x},${y}) scale(${k})`}><Path d={ART[p.toUpperCase()]} fill="#0003" transform="translate(3,4)" />
    <Path d={ART[p.toUpperCase()]} fill={w ? '#FFFDF6' : '#2A2522'} stroke={w ? '#3A2E22' : '#E8D9C0'} strokeWidth={3} strokeLinejoin="round" /></G>;
}

export function GameChess() {
  const on = useConfig(x => gamesOn(x.cfg.features) && x.cfg.features.game_chess === true);
  const me = useSession(s => s.accounts.find(a => a.id === s.activeId)); const names = [(me as any)?.name || 'You', 'Friend'];
  const { width } = useWindowDimensions(); const size = Math.min(width - 32, 384); const u = size / 8;
  const [s, setS] = useState<Chess>(chessNew); const [sel, setSel] = useState<number | null>(null); const [party, setParty] = useState(false);
  if (!on) return <Screen><Text style={T.small}>{$t("app.screens.games16.Chess.this_game_is_turned_off_by_vibeloop", "This game is turned off by VibeLoop.")}</Text></Screen>;
  const st = status(s); const over = st === 'checkmate' || st === 'stalemate' || st === 'draw50';
  const hints = sel != null ? targets(s, sel) : [];
  const tap = (i: number) => { if (over) return; const p = s.b[i]; const mine = !!p && (p === p.toUpperCase()) === s.white;
    if (sel != null && hints.includes(i)) { const n = play(s, name(sel) + name(i)); setS(n); setSel(null); if (status(n) === 'checkmate') setParty(true); return; }
    setSel(mine ? i : null); };
  const xy = (i: number) => ({ x: (i % 8) * u, y: (7 - Math.floor(i / 8)) * u });   // White at the bottom
  const last = s.history[s.history.length - 1]; const lastSq = last ? [sq(last.slice(0, 2)), sq(last.slice(2, 4))] : [];
  const king = inCheck(s) ? s.b.indexOf(s.white ? 'K' : 'k') : -1;
  const taken = (w: boolean) => { const all = 'PPPPPPPPNNBBRRQ'; const now = s.b.filter(p => p && (p === p.toUpperCase()) === w).map(p => p.toUpperCase()).join(''); let rest = all; for (const c of now) rest = rest.replace(c, ''); return rest; };
  return <Screen><View testID="game-chess">
    <View style={{ flexDirection: 'row', alignItems: 'center', gap: 8, marginBottom: S.sm }}>
      <View style={{ width: 28, height: 28, borderRadius: 14, backgroundColor: '#2A2522' }} /><Text style={{ fontWeight: '700', color: C.ink, flex: 1 }} numberOfLines={1}>{names[1]} (black){!s.white && !over ? ' · to move' : ''}</Text><Text style={T.small}>{taken(true).length ? `took ${taken(true).length}` : ''}</Text></View>
    <View testID="game-chess-board" style={{ alignSelf: 'center', borderRadius: 10, overflow: 'hidden', borderWidth: 4, borderColor: '#5C3A21' }}>
      <Svg width={size} height={size}>
        {Array.from({ length: 64 }, (_, i) => { const { x, y } = xy(i); const dark = (i % 8 + Math.floor(i / 8)) % 2 === 0;
          return <Rect key={`q${i}`} x={x} y={y} width={u} height={u} fill={i === sel ? PICK : i === king ? '#E5484D' : lastSq.includes(i) ? (dark ? '#C9A24A' : '#EBD48A') : dark ? DARK : LIGHT} onPress={() => tap(i)} />; })}
        {Array.from({ length: 8 }, (_, f) => <SText key={`f${f}`} fontFamily="sans-serif" x={f * u + u - 9} y={size - 4} fontSize={10} fill="#5C3A21">{'abcdefgh'[f]}</SText>)}
        {Array.from({ length: 8 }, (_, r) => <SText key={`r${r}`} fontFamily="sans-serif" x={3} y={(7 - r) * u + 12} fontSize={10} fill="#5C3A21">{r + 1}</SText>)}
        {s.b.map((p, i) => (p ? <G key={`p${i}`} onPress={() => tap(i)}><Piece p={p} {...xy(i)} u={u} /></G> : null))}
        {hints.map(i => { const { x, y } = xy(i); return s.b[i] ? <Circle key={`h${i}`} cx={x + u / 2} cy={y + u / 2} r={u * 0.44} fill="none" stroke={HINT} strokeWidth={3} opacity={0.6} onPress={() => tap(i)} />
          : <Circle key={`h${i}`} cx={x + u / 2} cy={y + u / 2} r={u * 0.15} fill={HINT} opacity={0.45} onPress={() => tap(i)} />; })}
      </Svg>
      <View style={{ position: 'absolute', left: 0, top: 0, width: size, height: size }} pointerEvents="box-none">{Array.from({ length: 64 }, (_, i) => { const { x, y } = xy(i);
        return <Pressable key={`b${i}`} accessibilityRole="button" accessibilityLabel={`${name(i)}${s.b[i] ? ` ${s.b[i]}` : ''}`} onPress={() => tap(i)} style={{ position: 'absolute', left: x, top: y, width: u, height: u }} />; })}</View>
    </View>
    <View style={{ flexDirection: 'row', alignItems: 'center', gap: 8, marginTop: S.sm }}>
      <View style={{ width: 28, height: 28, borderRadius: 14, backgroundColor: '#FFFDF6', borderWidth: 2, borderColor: '#3A2E22' }} /><Text style={{ fontWeight: '700', color: C.ink, flex: 1 }} numberOfLines={1}>{names[0]} (white){s.white && !over ? ' · to move' : ''}</Text><Text style={T.small}>{taken(false).length ? `took ${taken(false).length}` : ''}</Text></View>
    <Text style={[T.body, { textAlign: 'center', marginTop: S.sm, fontWeight: '700' }]}>{st === 'checkmate' ? `Checkmate: ${names[s.white ? 1 : 0]} wins` : st === 'stalemate' ? 'Stalemate: a draw' : st === 'draw50' ? 'Draw: 50 moves without a capture or pawn move' : st === 'check' ? 'Check!' : `${legal(s).length} moves possible`}</Text>
    {over || s.history.length ? <Btn kind="ghost" title={$t("app.screens.games16.Chess.new_game", "New game")} onPress={() => { setS(chessNew()); setSel(null); setParty(false); }} style={{ marginTop: S.sm }} /> : null}
    <Celebrate show={party} emoji={['♛', '🏆', '✨']} onDone={() => setParty(false)} />
  </View></Screen>;
}
