// Keeping playback inside the author's trim. The player's own loop restarts at 0 and knows nothing about the trim: with the start cut and
// the end left at the full length (what the editor saves when only the start is trimmed), every loop played the part that was cut.
export type Trim = { a: number; b: number };   // b = 0: to the end
const n = (x: unknown) => (typeof x === 'number' && Number.isFinite(x) && x > 0 ? x : 0);
/** null = not trimmed (the native loop is fine). */
export function trimOf(e?: { trimStart?: number; trimEnd?: number } | null): Trim | null {
  const a = n(e?.trimStart), b = n(e?.trimEnd); if (!a && !b) return null;
  return { a, b: b > a ? b : 0 };
}
/** Where the player must go from `t`, or null to carry on. 0.25 s of slack before the start, since a seek can report slightly early. */
export const correct = (tr: Trim | null, t: number): number | null => (tr && Number.isFinite(t) && ((tr.b && t >= tr.b) || t < tr.a - 0.25) ? tr.a : null);
/** Milliseconds until the next look: the usual 200, or exactly the end of the trim when it comes sooner (never under 16). */
export const nextLook = (tr: Trim | null, t: number, speed = 1): number => (tr && tr.b && tr.b > t ? Math.max(16, Math.min(200, ((tr.b - t) / (speed > 0 ? speed : 1)) * 1000)) : 200);
/** A shared moment narrows the trim and keeps the author's own in `own`. This gives the author's back. */
type Cut = { trimStart?: number; trimEnd?: number; own?: { trimStart: number; trimEnd: number } };
export const ownEdit = <T extends Cut | null | undefined>(e: T): T => (e?.own ? { ...e, ...e.own, own: undefined } : e);
/** The moment starts at or after the end of the video (an old or made-up link): it can't play. */
export const pastEnd = (e: Cut | null | undefined, duration: number) => !!e?.own && duration > 0 && n(e.trimStart) >= duration - 0.25;
