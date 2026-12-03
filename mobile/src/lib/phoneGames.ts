// Games people play on different phones, and the screen each opens in with { gameId }. Pure (tested).
import { GAME, GAME_SCREEN } from './competitions';
import type { ChatGame } from './chatGames';
export const PHONE_SCREEN: Record<string, string> = { ...GAME_SCREEN, mokshapatam: 'GameSnakes', football: 'GameFootball', footballmatch: 'GameFootballMatch', cricket: 'GameCricket', badminton: 'GameBadminton', badminton4: 'GameBadminton', volleyball: 'GameVolleyball' };
const NAME: Record<string, string> = { ...GAME, mokshapatam: 'Snakes & Ladders', football: 'Football', footballmatch: 'Football match', cricket: 'Cricket', badminton: 'Badminton', badminton4: 'Badminton doubles', volleyball: 'Volleyball' };
/** Badminton doubles is the same game, behind the same switch, for four phones. */
export const switchOf = (game: string) => (game === 'badminton4' ? 'badminton' : game);
export const phonesFor = (game: string) => (game === 'badminton4' ? 4 : 2);
export const boardOf = (game: string) => (Object.prototype.hasOwnProperty.call(PHONE_SCREEN, game) ? { route: PHONE_SCREEN[game], name: NAME[game] ?? game } : null);
/** Started from a chat's Games page: the games above, and the two the chat page draws itself. */
export const inChat = (id: string) => !!boardOf(id) || id === 'tictactoe' || id === 'wordchain';
/** What a person can do with one of these games in their chat. Seats are a maximum: Ludo has 4 and starts with 2. */
export const boardStep = (g: Pick<ChatGame, 'players' | 'seats' | 'minPlayers'>, me: string | null): 'play' | 'wait' | 'join' | 'full' => {
  const n = g.players.length; return g.players.includes(me ?? '') ? (n >= Math.max(2, g.minPlayers ?? 2) ? 'play' : 'wait') : n >= (g.seats ?? 2) ? 'full' : 'join';
};
/** What to say above the board of a two-phone game. */
export function matchLine(g: { status: string; state: any } | null, myTurn: boolean, me: string | null, other: string): string {
  const r = g?.state?.result;
  if (!g) return 'Loading…';
  if (r) return r.draw ? 'A draw' : r.winner === me ? 'You win' : `${other} wins`;
  if (g.status !== 'open') return 'This game is over';
  return !g.state?.players ? 'Waiting for players.' : myTurn ? 'Your turn' : `Waiting for ${other}`;
}
