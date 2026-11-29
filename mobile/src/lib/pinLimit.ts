/** Wrong vault PINs: five free, then a growing wait. Pure (test/pinLimit.test.ts).
 *  A correct PIN, real or decoy, changes nothing: otherwise the decoy could be used to clear the count, or the count would tell which PIN it was.
 *  One wrong entry is forgotten per hour, which is no faster than the longest wait lets anyone guess. */
export type Tries = { n: number; at: number; until: number };
export const FREE = 5; const HOUR = 3600_000;
export const WAITS = [30_000, 60_000, 2 * 60_000, 5 * 60_000, 15 * 60_000, HOUR];
export const NONE: Tries = { n: 0, at: 0, until: 0 };
const num = (x: unknown) => typeof x === 'number' && Number.isFinite(x) && x >= 0;
/** A stored value that makes no sense counts as a long row of wrong PINs, not as none. */
export const readTries = (v: unknown, now: number): Tries => { if (v == null) return NONE; const t = v as Tries; return num(t.n) && num(t.at) && num(t.until) ? t : { n: FREE, at: now, until: now + WAITS[0] }; };
/** Clock set back: the wait starts again instead of ending or lasting for years. */
export const settle = (t: Tries, now: number): Tries => {
  if (now < t.at) return { ...t, at: now, until: t.until > t.at ? now + Math.min(HOUR, t.until - t.at) : 0 };
  const gone = Math.floor((now - t.at) / HOUR); return gone > 0 ? { n: Math.max(0, t.n - gone), at: t.at + gone * HOUR, until: t.until } : t;
};
export const waitLeft = (t: Tries, now: number): number => Math.max(0, settle(t, now).until - now);
/** Counted before the PIN is checked, so closing the app during the check saves nothing. */
export const count = (t: Tries, now: number): Tries => { const s = settle(t, now); const n = s.n + 1; return { n, at: now, until: n >= FREE ? now + WAITS[Math.min(n - FREE, WAITS.length - 1)] : 0 }; };
export const say = (ms: number): string => { const s = Math.ceil(ms / 1000); return s < 60 ? `${s} second${s === 1 ? '' : 's'}` : `${Math.ceil(s / 60)} minute${s <= 60 ? '' : 's'}`; };
