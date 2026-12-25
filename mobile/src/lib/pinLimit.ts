/** Wrong vault PINs: five free, then a growing wait. Pure (test/pinLimit.test.ts).
 *  Time is only what passes while the app runs, on a clock the phone's settings can't move; what is left of a wait, and how far the next forgetting is,
 *  are stored and go on from there after a restart. The date and time of the phone are never looked at, so moving them does nothing.
 *  A correct PIN, real or decoy, changes nothing: otherwise the decoy could be used to clear the count, or the count would tell which PIN it was. */
import { plural } from './plural';
export type Tries = { n: number; wait: number; run: number };
export const FREE = 5; export const HOUR = 3600_000; const MAX_N = 1000;
export const WAITS = [30_000, 60_000, 2 * 60_000, 5 * 60_000, 15 * 60_000, HOUR];
export const NONE: Tries = { n: 0, wait: 0, run: 0 };
const num = (x: unknown, max: number) => typeof x === 'number' && Number.isFinite(x) && x >= 0 && x <= max;
/** A stored value that makes no sense counts as a row of wrong PINs, not as none, and never as more than a short wait. */
export const readTries = (v: unknown): Tries => { if (v === null || v === undefined) return NONE; const t = v as Tries; return num(t.n, MAX_N) && Number.isInteger(t.n) && num(t.wait, HOUR) && num(t.run, HOUR) ? { n: t.n, wait: t.wait, run: t.run } : { n: FREE, wait: WAITS[0], run: 0 }; };
/** ms of running time went by: the wait shrinks, and one wrong entry is forgotten per hour. */
export const pass = (t: Tries, ms: number): Tries => { const d = Number.isFinite(ms) && ms > 0 ? ms : 0; const run = t.run + d; const n = Math.max(0, t.n - Math.floor(run / HOUR)); return { n, wait: Math.max(0, t.wait - d), run: n ? run % HOUR : 0 }; };
/** Counted before the PIN is checked, so closing the app during the check saves nothing. */
export const count = (t: Tries): Tries => { const n = Math.min(MAX_N, t.n + 1); return { n, wait: n >= FREE ? WAITS[Math.min(n - FREE, WAITS.length - 1)] : 0, run: t.run }; };
export const say = (ms: number): string => { const s = Math.ceil(ms / 1000); return s < 60 ? `${s} ${plural(s, 'second', 'seconds')}` : `${Math.ceil(s / 60)} ${plural(Math.ceil(s / 60), 'minute', 'minutes')}`; };
