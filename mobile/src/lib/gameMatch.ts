// One game on two phones: the server keeps the game and judges every move (chat_games.py). The screens draw it.
import { useCallback, useEffect, useRef, useState } from 'react';
import { call, useSession } from './api';
import { onEvent, useRealtime } from './realtime';

export type MatchGame = { id: string; version: number; status: 'open' | 'done' | 'expired'; players: string[]; turn?: string | null; state: any };
export function useGameMatch(gameId?: string) {
  const me = useSession(s => s.activeId); const live = useRealtime(s => s.status);
  const [g, setG] = useState<MatchGame | null>(null); const [busy, setBusy] = useState(false); const [msg, setMsg] = useState<string | null>(null);
  const sending = useRef(false);
  const took = (n: MatchGame) => setG(old => (old && old.id === n.id && old.version > n.version ? old : n));   // a late answer never takes the game back
  const load = useCallback(async () => { if (!gameId) return; try { took(await call<MatchGame>('GET', `/games/${encodeURIComponent(gameId)}`)); setMsg(null); } catch (e: any) { setMsg(e?.message ?? 'Could not load the game'); } }, [gameId]);
  useEffect(() => { if (!gameId) return; load(); const off = onEvent('game.updated', ev => { if (ev?.gameId === gameId) load(); }); return () => { off(); }; }, [gameId, load, live]);   // again after a reconnect: a move may have been missed
  const send = async (move: object): Promise<boolean> => {
    if (!g || sending.current) return false; sending.current = true; setBusy(true); setMsg(null);
    try { took(await call<MatchGame>('POST', `/games/${encodeURIComponent(g.id)}/move`, { version: g.version, move })); return true; }
    catch (e: any) { await load(); setMsg(e?.message ?? 'Move not sent'); return false; }
    finally { sending.current = false; setBusy(false); }
  };
  const players: string[] = g?.state?.players ?? g?.players ?? []; const seat = me ? players.indexOf(me) : -1;
  return { g, busy, msg, load, send, seat, ready: !!g && !g.state?._wait && players.length > 1, myTurn: !!g && g.status === 'open' && !g.state?._wait && g.turn === me && !busy };
}
/** What to say above the board. Pure. */
export function matchLine(m: { status: string; waiting: boolean; mine: boolean; winner?: string | null; draw?: boolean; result: boolean; me: string | null }, other: string): string {
  if (m.result) return m.draw ? 'A draw' : m.winner === m.me ? 'You win' : `${other} wins`;
  if (m.status !== 'open') return 'This game is over';
  return m.waiting ? `Waiting for ${other} to join` : m.mine ? 'Your turn' : `Waiting for ${other}`;
}
