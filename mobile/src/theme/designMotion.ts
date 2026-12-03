// R110: one motion key, each design draws it its own way (docs/design/MOTION_MASTER.md "How each design draws a family").
// The admin's switch and the phone's Reduce Motion still decide WHETHER a motion runs; this only decides HOW. No design = today's motion.
import type { DesignName, SixName } from './designs';
import { ELEVEN, isEleven } from './eleven';
export type MotionStyle = { ms: number | null; bounce: number; speed: number; rise: number; slide: number; popFrom: number; depth: boolean };
const TODAY: MotionStyle = { ms: null, bounce: 12, speed: 16, rise: 16, slide: 24, popFrom: 0.6, depth: false };
const BY: Record<SixName, MotionStyle> = {
  stage: { ms: 220, bounce: 4, speed: 18, rise: 0, slide: 0, popFrom: 0.92, depth: true },      // from depth: card scales 0.96 → 1, one firm settle
  tiles: { ms: 160, bounce: 0, speed: 24, rise: 10, slide: 32, popFrom: 0.85, depth: false },   // snappy, flat, no bounce
  aura: { ms: 280, bounce: 8, speed: 10, rise: 12, slide: 16, popFrom: 0.8, depth: false },     // drifts up 12 px, one soft settle
  saffron: { ms: 200, bounce: 3, speed: 18, rise: 10, slide: 20, popFrom: 0.9, depth: false },  // crisp, square
  clean: { ms: 240, bounce: 2, speed: 14, rise: 8, slide: 12, popFrom: 0.94, depth: false },    // calm, mostly fade
  midnight: { ms: 260, bounce: 6, speed: 12, rise: 14, slide: 18, popFrom: 0.88, depth: true }, // glides up out of the dark
};
export const motionStyle = (d: DesignName | null | undefined): MotionStyle => isEleven(d) ? ELEVEN[d].motion : (d && BY[d]) || TODAY;
