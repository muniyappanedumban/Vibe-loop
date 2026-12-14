// Make screen, swipe layout (features.makeSwipe, owner 13 Dec): Drop · Thought · Blink side by side; a sideways swipe moves one step.
export const MODES = ['post', 'thought', 'story'] as const;
export type MakeMode = typeof MODES[number];
/** Swipe left (dx < 0) goes to the next kind, right to the previous; short swipes and the ends stay put. */
export function nextMode(cur: MakeMode, dx: number): MakeMode {
  if (Math.abs(dx) < 60) return cur;
  const i = MODES.indexOf(cur) + (dx < 0 ? 1 : -1);
  return MODES[Math.max(0, Math.min(MODES.length - 1, i))];
}
