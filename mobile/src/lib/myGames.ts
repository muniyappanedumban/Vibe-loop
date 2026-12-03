// R135 §2: the person's own ON/OFF for a game, under the admin's. The server keeps it (PUT /me/games/{id}, GET /games/registry `mine`);
// this is the one place the app asks it, so a game turned off for oneself is off wherever it is opened from.
import { create } from 'zustand';
import { onLeave } from './accountScope';
type Row = { id: string; open?: boolean; mine?: boolean };
/** `open` from the server means the admin allows it AND the person has it on, except the old chat games, which stay open whatever the person chose. */
export const mineNow = <G extends Row>(g: G, features: Record<string, unknown>): G & { admin: boolean } => ({ ...g, admin: g.open === true || features[`game_${g.id}`] === true, open: g.open === true && g.mine !== false });
/** Two games can share one screen: it closes only when every one of them is turned off. Unknown = not turned off. */
export function routeOff(route: string, routes: Record<string, string>, mine: Record<string, boolean>): string[] {
  const ids = Object.keys(routes).filter(id => routes[id] === route && id in mine); return ids.length && ids.every(id => !mine[id]) ? ids : [];
}
export const useMyGames = create<{ mine: Record<string, boolean>; loaded: boolean }>(() => ({ mine: {}, loaded: false }));
export const tookRegistry = (rows: Row[]) => useMyGames.setState({ loaded: true, mine: Object.fromEntries(rows.map(g => [g.id, g.mine !== false])) });
export const tookOne = (id: string, on: boolean) => useMyGames.setState(s => ({ mine: { ...s.mine, [id]: on } }));
onLeave(() => useMyGames.setState({ mine: {}, loaded: false }));   // the next account has its own choices
