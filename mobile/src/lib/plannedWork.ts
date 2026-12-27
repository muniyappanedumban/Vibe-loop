// UX gap 10 (features.maintenanceHeadsUp, OFF): which planned work to mention before it starts. Pure, so node:test covers it.
export type Soon = { title: string; body?: string | null; startsAt: number; until?: number | null };
export const SOON_AHEAD_MS = 48 * 3_600_000;
/** The planned work to mention now: starting within SOON_AHEAD_MS, not closed by the person. Pure. */
export function nextPlanned(notices: { title: string; body?: string | null; startsAt?: number | null; until?: number | null }[] | null | undefined, now: number, closed: string | null): Soon | null {
  const up = (notices ?? []).filter((n): n is Soon => typeof n.startsAt === 'number' && n.startsAt > now && n.startsAt - now <= SOON_AHEAD_MS).sort((a, b) => a.startsAt - b.startsAt);
  return up.find(n => soonKey(n) !== closed) ?? null;
}
/** Planned maintenance that touches this person (app-config plannedWork, OFF): the whole app, a part or a feature, in their zone. */
export type Mine = { key: string; app: boolean; part?: string | null; title: string; body?: string; startsAt: number; until: number };
/** The person's own rows first; from the public list only what staff wrote as a notice, because planned maintenance there counts for other zones too. Pure. */
export const allSoon = (mine: Mine[] | null | undefined, notices: { title: string; startsAt?: number | null; planned?: boolean }[] | null | undefined) => [...(mine ?? []), ...(notices ?? []).filter(n => !n.planned)];
/** A part or a feature that is paused right now (the whole app has its own page), not closed by the person. Pure. */
export const pausedNow = (mine: Mine[] | null | undefined, now: number, closed: string | null): Soon | null => (mine ?? []).find(w => !w.app && w.startsAt <= now && now < w.until && soonKey(w) !== closed) ?? null;
export const soonKey = (n: Soon) => `${n.startsAt}:${n.title}`;
