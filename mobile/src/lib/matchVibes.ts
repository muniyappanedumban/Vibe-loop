// L998 Match Vibes (features.matchVibes, OFF): a fan room per match. No betting, odds, money predictions or fantasy points. Pure helpers.
export type Match = { id: string; sport: string; home: string; away: string; startAt: number; venue?: string; opensAt: number; closesAt: number; state: 'soon' | 'open' | 'closed'; noBetting: string };
/** R135 no emojis: the room's reactions are our own icons; the server knows them by these names. */
export const MATCH_REACTIONS = ['flame', 'heart', 'star', 'bolt', 'trophy', 'smile'] as const;
export const NO_BETTING = 'No betting. No odds, no money predictions, no fantasy points: just fans talking.';

/** "Room opens in 40 min", "Live room", "Closed" from the times the server gave. */
export function matchStatus(m: Pick<Match, 'opensAt' | 'closesAt'>, now: number): 'soon' | 'open' | 'closed' {
  return now < m.opensAt ? 'soon' : now <= m.closesAt ? 'open' : 'closed';
}

export function minutesTo(at: number, now: number): number { return Math.max(0, Math.ceil((at - now) / 60000)); }

/** The badge next to a fan's message: the team they support, if they picked one. */
export function sideTeam(m: Pick<Match, 'home' | 'away'>, side?: string | null): string | null {
  return side === 'home' ? m.home : side === 'away' ? m.away : null;
}
