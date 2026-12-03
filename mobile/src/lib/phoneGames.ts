// Games people play on different phones, and the screen each opens in with { gameId }. Pure (tested).
import { GAME_SCREEN } from './competitions';
export const PHONE_SCREEN: Record<string, string> = { ...GAME_SCREEN, mokshapatam: 'GameSnakes', football: 'GameFootball', cricket: 'GameCricket' };
/** Started from a chat's Games page: the games above, and the two the chat page draws itself. */
export const inChat = (id: string) => id in PHONE_SCREEN || id === 'tictactoe' || id === 'wordchain';
/** What to say above the board of a two-phone game. */
export function matchLine(g: { status: string; state: any } | null, myTurn: boolean, me: string | null, other: string): string {
  const r = g?.state?.result;
  if (!g) return 'Loading…';
  if (r) return r.draw ? 'A draw' : r.winner === me ? 'You win' : `${other} wins`;
  if (g.status !== 'open') return 'This game is over';
  return !g.state?.players ? 'Waiting for players.' : myTurn ? 'Your turn' : `Waiting for ${other}`;
}
