// R44 #8, play across phones in a chat (vibeloop2 60d776e4, features.chatGames OFF). Pure helpers (tested).
// Games are our own: Three in a Row (line3), Number Hunch (guess), Word Chain (chain).
import { isLight, type LightGame } from './live27/play';
export type ChatGame = { id: string; convId: string; game: 'line3' | 'guess' | 'chain' | 'four' | LightGame; players: string[]; turn?: string | null; version: number; status: 'open' | 'done' | 'expired';
  state: any; seats?: number; minPlayers?: number; expiresAt?: number; mine?: boolean };
export const GAME_NAMES: Record<ChatGame['game'], string> = { line3: 'Three in a Row', guess: 'Number Hunch', chain: 'Word Chain', four: 'Four in a Row', ghostRun: 'Ghost run', secretDoor: 'Secret door', lightHockey: 'Light hockey', laserLine: 'Laser line' };
/** The games of this list with a switch of their own: offered only while it is on. */
export const OWN_SWITCH: Partial<Record<ChatGame['game'], string>> = { four: 'fourInRow', ghostRun: 'ghostRun', secretDoor: 'secretDoor', lightHockey: 'lightHockey', laserLine: 'laserLine' };
export const offered = (features: any) => (Object.keys(GAME_NAMES) as ChatGame['game'][]).filter(k => !OWN_SWITCH[k] || features?.[OWN_SWITCH[k]!] === true);
export const MAX_OPEN = 3;
/** Open for everybody all day (server live_games.SIDE): they take none of the three places. */
const SIDE: readonly string[] = ['ghostRun', 'laserLine'];
export const placesUsed = (open: Pick<ChatGame, 'game'>[]) => open.filter(g => !SIDE.includes(g.game)).length;
/** This game already waits for somebody: a friend joins it from the list, so two people never sit waiting in two games. */
export const waitsAlready = (open: Startable[], k: string) => open.some(g => g.game === k && (g.mine ? (g.players?.length ?? 9) < (g.minPlayers ?? 2) && g.seats !== 1 && !g.state?.together : (g.players?.length ?? 9) < (g.seats ?? 0)));
type Startable = Pick<ChatGame, 'game' | 'mine'> & Partial<Pick<ChatGame, 'players' | 'seats' | 'minPlayers' | 'state'>>;
export const mayStart = (open: Startable[], k: ChatGame['game']) => { if (waitsAlready(open, k)) return false; if (!SIDE.includes(k)) return placesUsed(open) < MAX_OPEN; const same = open.filter(g => g.game === k); return same.length < MAX_OPEN && !same.some(g => g.mine); };
/** Somebody else may still sit down; Number Hunch is for one person, the others look on. */
export const hasSeat = (g: Pick<ChatGame, 'players' | 'seats'>) => g.players.length < (g.seats ?? 2);
/** A move the server will take: line3 0–8 on an empty cell, guess 1–100, chain one word. Never sends what can't be right. */
export function validMove(g: ChatGame, move: unknown): boolean {
  if (g.game === 'ghostRun' && (move as any)?.drop === true) return true;      // a run can be taken back when it is over, too
  if (g.status !== 'open') return false;
  if (isLight(g.game)) return !!move && typeof move === 'object';      // the server checks what is in it
  if (g.game === 'line3') return Number.isInteger(move) && (move as number) >= 0 && (move as number) <= 8 && g.state?.cells?.[move as number] == null;
  if (g.game === 'four') return Number.isInteger(move) && (move as number) >= 0 && (move as number) <= 6 && g.state?.cells?.[move as number] == null;      // the top place of the column is free
  if (g.game === 'guess') return Number.isInteger(move) && (move as number) >= 1 && (move as number) <= 100;
  return typeof move === 'string' && /^\S{1,30}$/.test(move.trim());
}
/** 409 = someone moved first: say so and show the fresh game. */
export const STALE = 'Someone moved first. Here is the game now.';
/** Seats not filled yet: nobody can move (the server answers 'Waiting for a second player'). */
// seats is a MAXIMUM (chain allows 12); the minimum comes from the server's minPlayers, else this list (vibeloop2).
export const MIN_PLAYERS: Record<ChatGame['game'], number> = { line3: 2, guess: 1, chain: 1, four: 2, ghostRun: 1, secretDoor: 2, lightHockey: 2, laserLine: 1 };
export const minPlayers = (g: ChatGame) => g.minPlayers ?? MIN_PLAYERS[g.game] ?? 1;
export const waitingForPlayers = (g: ChatGame) => g.status === 'open' && g.players.length < minPlayers(g) && !g.state?.together;      // together: a door that was begun with others goes on with whoever is left
export const myTurn = (g: ChatGame, me: string | null) => g.status === 'open' && !waitingForPlayers(g) && (!g.turn || g.turn === me);
