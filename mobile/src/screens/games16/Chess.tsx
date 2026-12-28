import { svgFace } from '../../theme/skylineFonts';
import { OffNote } from '../../components/OffNote';
// R77 first playable: Chess, full rules (lib/games16/chess), pass-the-phone. Board and pieces are our own drawings (react-native-svg).
// Tap a piece to see its moves, tap a square to move. Switch: chatGames AND game_chess (OFF).
// R79: vs the computer = the server's chess_ai at the hardest level (no level picker); the server judges every move. Pass-the-phone stays.
import { t as $t } from '../../lib/config';
import React, { useEffect, useState } from 'react';
import AsyncStorage from '@react-native-async-storage/async-storage';
import { AppState, View, Text, Pressable, useWindowDimensions } from 'react-native';
import Svg, { Rect, G, Path, Circle, Text as SText } from 'react-native-svg';
import { Screen, Header, Btn } from '../../components/UI';
import { FindPlayer } from '../../components/FindPlayer';
import { GamePlayers } from '../../components/GamePlayers';
import { GameSound } from '../../components/GameSound';
import { PlayAgain } from '../../components/PlayAgain';
import { GameRound } from '../../components/GameRound';
import { C, T, S } from '../../theme/tokens';
import { useConfig } from '../../lib/config';
import { useSession, call, online } from '../../lib/api';
import { gamesOn } from '../../lib/games';
import { onEvent } from '../../lib/realtime';
import { Celebrate, Fx, useMotion } from '../../lib/motion';
import { chessNew, lastSpecial, play, status, targets, legal, sq, name, inCheck, fromServer, type Chess } from '../../lib/games16/chess';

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

const CPU_KEY = 'vl.chess.cpu';   // the open vs-computer game on this phone, so leaving the screen never strands it (the server allows one)
/** The exact move to send: a pawn reaching the last rank becomes a queen (same as pass-the-phone). Null if not legal. Pure. */
/** Forget the stored game id only when the server says the game is gone (404/410); a blip or a 5xx keeps it. Pure. */
export const forgetOn = (e: any) => e?.status === 404 || e?.status === 410;
export function cpuMove(s: Chess, m: string): string | null { const L = legal(s); return L.includes(m) ? m : L.includes(m + 'q') ? m + 'q' : null; }
/** The server's result in words (chess.py: winner = a player id or null, plus a reason). Pure. */
export function cpuResult(r: { winner?: string | null; draw?: boolean; reason?: string }, names: string[]): string {
  if (r.draw) return `Draw: ${r.reason ?? 'agreed'}`;
  const who = r.winner === 'computer' ? names[1] : names[0]; return `${who} ${who === 'You' ? 'win' : 'wins'}${r.reason ? ` (${r.reason})` : ''}`;
}

/** A competition match: what its result means for me. Pure. */
export function matchResult(r: { winner?: string | null; draw?: boolean; reason?: string }, me: string | null, other: string, again = true): string {   // again: a competition's draw is played again
  if (r.draw) return `Draw: ${r.reason ?? 'agreed'}${again ? '. You play again.' : ''}`;
  return `${r.winner === me ? 'You win' : `${other} wins`}${r.reason ? ` (${r.reason})` : ''}`;
}

/** route.params.gameId = a competition match: the same board, the other side is a person (Competitions.tsx). */
export function GameChess({ route, navigation }: any = {}) {
  const matchId: string | undefined = route?.params?.gameId; const other: string = route?.params?.other || 'Opponent'; const myId = useSession(x => x.activeId);
  const on = useConfig(x => gamesOn(x.cfg.features) && x.cfg.features.game_chess === true);
  const me = useSession(s => s.accounts.find(a => a.id === s.activeId)); const myName = (me as any)?.name || 'You';
  const { width } = useWindowDimensions(); const size = Math.min(width - 32, 384); const u = size / 8;
  const [local, setLocal] = useState<Chess>(chessNew); const [sel, setSel] = useState<number | null>(null); const [party, setParty] = useState(false);
  const [cpu, setCpu] = useState<any | null>(null); const [busy, setBusy] = useState(false); const [msg, setMsg] = useState<string | null>(null);
  const loadMatch = () => (matchId ? call<any>('GET', `/games/${encodeURIComponent(matchId)}`).then(g => { setCpu(g); setMsg(null); }).catch(e => setMsg(e?.message ?? 'Could not load')) : undefined);
  useEffect(() => { if (!matchId) return; loadMatch(); const off = onEvent('game.updated', ev => { if (ev?.gameId === matchId) loadMatch(); });
    const back = navigation?.addListener?.('focus', loadMatch), front = AppState.addEventListener('change', x => { if (x === 'active') loadMatch(); });   // a match lasts days: an event can be missed while the phone sleeps
    return () => { off(); back?.(); front.remove(); }; }, [matchId]);
  useEffect(() => { if (matchId) return; AsyncStorage.getItem(CPU_KEY).then(id => { if (id && online()) call<any>('GET', `/games/${encodeURIComponent(id)}`).then(g => { if (g?.status === 'open') setCpu(g); else AsyncStorage.removeItem(CPU_KEY); }).catch(e => { if (forgetOn(e)) AsyncStorage.removeItem(CPU_KEY); }); }).catch(() => {}); }, []);   // a network blip keeps the id; the server also hands the open game back on the next start
  const startCpu = () => { if (!online()) { setMsg('Playing the computer needs a connection.'); return; } setBusy(true); setMsg(null); setParty(false);
    call<any>('POST', '/games/computer', { game: 'chess' }).then(g => { setCpu(g); setSel(null); AsyncStorage.setItem(CPU_KEY, g.id).catch(() => {}); }).catch(e => setMsg(e?.message ?? 'Could not start')).finally(() => setBusy(false)); };
  const sendCpu = (move: object) => { if (!cpu || busy) return; setBusy(true); setMsg(null);
    call<any>('POST', `/games/${cpu.id}/move`, { version: cpu.version, move }).then(g => { setCpu(g); if (!matchId && g?.status !== 'open') AsyncStorage.removeItem(CPU_KEY).catch(() => {}); if (g?.state?.result?.winner && (matchId ? g.state.result.winner === myId : g.state.result.winner !== 'computer')) setParty(true); })
      .catch(async e => { await loadMatch(); setMsg(e?.message ?? 'Move not sent'); }).finally(() => setBusy(false)); };
  const white = !matchId || cpu?.players?.[0] === myId || cpu?.state?.colour?.[myId ?? ''] === 'w'; const vsCpu = !!cpu || !!matchId; const s: Chess = vsCpu ? fromServer(cpu?.state) : local; const setS = setLocal;
  const names = matchId ? (white ? [myName, other] : [other, myName]) : [myName, vsCpu ? $t("app.screens.games16.Chess.computer", "Computer") : 'Friend'];
  const moMove = useMotion('glow.game_chess_piece_move'); const moCapture = useMotion('glow.game_chess_capture'); const moCheck = useMotion('glow.game_chess_check'); const moMate = useMotion('glow.game_chess_mate'); const moCastle = useMotion('glow.game_chess_castle'); const moPromote = useMotion('glow.game_chess_promote');   // hooks before the early return
  if (!on) return <Screen><Header title={$t("app.screens.games16.Chess.title", "Chess")} /><OffNote text={$t("app.screens.games16.Chess.this_game_is_turned_off_by_vibeloop", "This game is turned off by LoopVib.")} of={['chatGames', 'game_chess']} /></Screen>;
  if (matchId && !cpu) return <Screen><Header title={$t("app.screens.games16.Chess.title", "Chess")} /><Text style={T.small}>{msg ?? 'Loading…'}</Text>{msg ? <Btn small kind="ghost" title={$t("app.screens.games16.Chess.try_again", "Try again")} onPress={loadMatch} /> : null}</Screen>;
  const st = status(s); const over = st === 'checkmate' || st === 'stalemate' || st === 'draw50' || (vsCpu && cpu?.status !== 'open');
  const hints = sel != null ? targets(s, sel) : [];
  const tap = (i: number) => { if (over || (vsCpu && (busy || s.white !== white))) return; const p = s.b[i]; const mine = !!p && (p === p.toUpperCase()) === s.white;
    if (sel != null && hints.includes(i)) { if (vsCpu) { const m = cpuMove(s, name(sel) + name(i)); setSel(null); if (m) sendCpu({ uci: m }); return; }
      const n = play(s, name(sel) + name(i)); setS(n); setSel(null); if (status(n) === 'checkmate') setParty(true); return; }
    setSel(mine ? i : null); };
  const xy = (i: number) => (white ? { x: (i % 8) * u, y: (7 - Math.floor(i / 8)) * u } : { x: (7 - (i % 8)) * u, y: Math.floor(i / 8) * u });   // one's own side at the bottom
  const last = s.history[s.history.length - 1]; const lastSq = last ? [sq(last.slice(0, 2)), sq(last.slice(2, 4))] : [];
  const king = inCheck(s) ? s.b.indexOf(s.white ? 'K' : 'k') : -1;
  const captured = 32 - s.b.filter(Boolean).length;   // pieces off the board: changes only on a capture
  const taken = (w: boolean) => { const all = 'PPPPPPPPNNBBRRQ'; const now = s.b.filter(p => p && (p === p.toUpperCase()) === w).map(p => p.toUpperCase()).join(''); let rest = all; for (const c of now) rest = rest.replace(c, ''); return rest; };
  const side = (w: boolean) => <View style={{ flexDirection: 'row', alignItems: 'center', gap: 8, marginVertical: S.sm }}>
    <View style={{ width: 28, height: 28, borderRadius: 14, backgroundColor: w ? '#FFFDF6' : '#2A2522', borderWidth: w ? 2 : 0, borderColor: '#3A2E22' }} /><Text style={{ fontWeight: '700', color: C.ink, flex: 1 }} numberOfLines={1}>{names[w ? 0 : 1]} ({w ? 'white' : 'black'}){s.white === w && !over ? ' · to move' : ''}</Text><Text style={T.small}>{taken(!w).length ? `took ${taken(!w).length}` : ''}</Text></View>;
  return <Screen><Header title={$t("app.screens.games16.Chess.title", "Chess")} /><View testID="game-chess">
    {!matchId && cpu?.status !== 'open' && navigation ? <FindPlayer game="chess" navigation={navigation} /> : null}
    {matchId ? <GamePlayers other={other} route={route} /> : null}
    {matchId ? <PlayAgain g={cpu} other={other} navigation={navigation} route={route} /> : null}
    <GameRound game="chess" />
    {matchId ? <Text style={[T.small, { marginBottom: S.sm }]}>{!cpu ? 'Loading…' : cpu.status !== 'open' ? 'This match is over.' : s.white === white ? 'Your turn' : `Waiting for ${other}`}</Text> : <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 8, marginBottom: S.sm }}>
      <Btn small kind={vsCpu ? 'prism' : 'ghost'} title={vsCpu ? $t("app.screens.games16.Chess.playing_the_computer", "Playing the computer") : $t("app.screens.games16.Chess.play_the_computer", "Play the computer")} disabled={busy || vsCpu} onPress={startCpu} />
      <Btn small kind={vsCpu ? 'ghost' : 'prism'} title={$t("app.screens.games16.Chess.pass_the_phone", "Pass the phone")} disabled={busy || (vsCpu && cpu?.status === 'open')} onPress={() => { setCpu(null); setSel(null); }} />
    </View>}
    {vsCpu && !matchId ? <Text style={[T.small, { marginBottom: S.sm }]}>{busy ? $t("app.screens.games16.Chess.computer_thinking", "The computer is thinking…") : $t("app.screens.games16.Chess.you_are_white_strongest", "You are white. The computer always plays its strongest.")}</Text> : null}
    {msg ? <Text style={[T.small, { color: C.danger, marginBottom: S.sm }]}>{msg}</Text> : null}
    {side(!white)}
    <View testID="game-chess-board" style={{ alignSelf: 'center', borderRadius: 10, overflow: 'hidden', borderWidth: 4, borderColor: '#5C3A21' }}>
      <Svg width={size} height={size}>
        {Array.from({ length: 64 }, (_, i) => { const { x, y } = xy(i); const dark = (i % 8 + Math.floor(i / 8)) % 2 === 0;
          return <Rect key={`q${i}`} x={x} y={y} width={u} height={u} fill={i === sel ? PICK : i === king ? '#E5484D' : lastSq.includes(i) ? (dark ? '#C9A24A' : '#EBD48A') : dark ? DARK : LIGHT} onPress={() => tap(i)} />; })}
        {Array.from({ length: 8 }, (_, f) => <SText key={`f${f}`} fontFamily={svgFace() ?? 'sans-serif'} x={(white ? f : 7 - f) * u + u - 9} y={size - 4} fontSize={11} fill="#5C3A21">{'abcdefgh'[f]}</SText>)}
        {Array.from({ length: 8 }, (_, r) => <SText key={`r${r}`} fontFamily={svgFace() ?? 'sans-serif'} x={3} y={(white ? 7 - r : r) * u + 12} fontSize={11} fill="#5C3A21">{r + 1}</SText>)}
        {s.b.map((p, i) => (p ? <G key={`p${i}`} onPress={() => tap(i)}><Piece p={p} {...xy(i)} u={u} /></G> : null))}
        {hints.map(i => { const { x, y } = xy(i); return s.b[i] ? <Circle key={`h${i}`} cx={x + u / 2} cy={y + u / 2} r={u * 0.44} fill="none" stroke={HINT} strokeWidth={3} opacity={0.6} onPress={() => tap(i)} />
          : <Circle key={`h${i}`} cx={x + u / 2} cy={y + u / 2} r={u * 0.15} fill={HINT} opacity={0.45} onPress={() => tap(i)} />; })}
      </Svg>
      <View style={{ position: 'absolute', left: 0, top: 0, width: size, height: size }} pointerEvents="box-none">{Array.from({ length: 64 }, (_, i) => { const { x, y } = xy(i);
        return <Pressable key={`b${i}`} accessibilityRole="button" accessibilityLabel={`${name(i)}${s.b[i] ? ` ${s.b[i]}` : ''}`} onPress={() => tap(i)} style={{ position: 'absolute', left: x, top: y, width: u, height: u }} />; })}</View>
    </View>
    {side(white)}
    {/* R124 game motions (area 'games', each OFF until the admin turns it on; master + Reduce Motion stop them). Only the status line moves, never the board. */}
    <Fx on={moCastle && lastSpecial(s) === 'castle'} kind="rise" changesOnly trigger={s.history.length}><Fx on={moPromote && lastSpecial(s) === 'promote'} kind="stamp" changesOnly trigger={s.history.length}><Fx on={moMove} kind="slide" changesOnly trigger={s.history.length}><Fx on={moCapture} kind="pop" changesOnly trigger={captured}><Fx on={moCheck && st === 'check'} kind="pop" changesOnly trigger={s.history.length}><Fx on={moMate && over} kind="rise" changesOnly trigger={over}>
    <Text style={[T.body, { textAlign: 'center', marginTop: S.sm, fontWeight: '700' }]}>{vsCpu && cpu?.state?.result ? (matchId ? matchResult(cpu.state.result, myId, other, !!cpu.convId?.startsWith('comp:')) : cpuResult(cpu.state.result, names)) : st === 'checkmate' ? `Checkmate: ${names[s.white ? 1 : 0]} wins` : st === 'stalemate' ? 'Stalemate: a draw' : st === 'draw50' ? 'Draw: 50 moves without a capture or pawn move' : st === 'check' ? 'Check!' : `${legal(s).length} moves possible`}</Text>
    </Fx></Fx></Fx></Fx></Fx></Fx>
    {vsCpu ? (cpu?.status === 'open' ? <Btn kind="ghost" title={$t("app.screens.games16.Chess.resign", "Resign")} disabled={busy} onPress={() => sendCpu({ resign: true })} style={{ marginTop: S.sm }} />
      : matchId ? null : <Btn kind="ghost" title={$t("app.screens.games16.Chess.new_game_vs_computer", "New game vs the computer")} disabled={busy} onPress={startCpu} style={{ marginTop: S.sm }} />)
      : over || s.history.length ? <Btn kind="ghost" title={$t("app.screens.games16.Chess.new_game", "New game")} onPress={() => { setS(chessNew()); setSel(null); setParty(false); }} style={{ marginTop: S.sm }} /> : null}
    <GameSound key={cpu?.id} cues={[['move', s.history.length], ['hit', captured], ['win', party ? 1 : 0]]} />
    <Celebrate show={party} onDone={() => setParty(false)} />
  </View></Screen>;
}
