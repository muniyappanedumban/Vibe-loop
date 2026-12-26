// UX gap 10 (features.maintenanceHeadsUp, OFF): which planned work to mention before it starts. Pure, so node:test covers it.
export type Soon = { title: string; body?: string | null; startsAt: number; until?: number | null };
export const SOON_AHEAD_MS = 48 * 3_600_000;
/** The planned work to mention now: starting within SOON_AHEAD_MS, not closed by the person. Pure. */
export function nextPlanned(notices: { title: string; body?: string | null; startsAt?: number | null; until?: number | null }[] | null | undefined, now: number, closed: string | null): Soon | null {
  const up = (notices ?? []).filter((n): n is Soon => typeof n.startsAt === 'number' && n.startsAt > now && n.startsAt - now <= SOON_AHEAD_MS).sort((a, b) => a.startsAt - b.startsAt);
  return up.find(n => soonKey(n) !== closed) ?? null;
}
export const soonKey = (n: Soon) => `${n.startsAt}:${n.title}`;
