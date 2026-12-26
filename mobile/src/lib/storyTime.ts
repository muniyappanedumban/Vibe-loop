/** How far a Story has run. One tick adds its part; the end is told once, and nothing runs past it. Pure (test/storyTime.test.ts). */
export const TICK_MS = 100;
export function tick(at: number, part: number): { at: number; ended: boolean } {
  if (at >= 1) return { at: 1, ended: false };
  const to = Math.min(1, at + (part > 0 ? part : 0));
  return { at: to > 0.999 ? 1 : to, ended: to > 0.999 };      // fifty times 0.02 is a hair under 1
}
