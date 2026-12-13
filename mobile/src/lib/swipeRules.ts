// Finger rules shared by the swipe rows and chat bubbles (simple version, H). Pure: test/inbox.test.ts.
export const ACTION_W = 76;      // one button behind a row: wider than the 44 a finger needs
export const REPLY_AT = 56;      // pull a message this far to reply
export const CANCEL_AT = 90;     // slide a held mic this far left to drop the note
/** A sideways pull, not a scroll: far enough, and clearly more across than down. */
export const sideways = (dx: number, dy: number) => Math.abs(dx) > 14 && Math.abs(dx) > Math.abs(dy) * 2;
/** Where a row rests after the finger lifts: closed, or open on the side it was pulled to. Past half of that side's buttons it opens. */
export function restAt(x: number, left: number, right: number): number {
  const l = left * ACTION_W, r = right * ACTION_W;
  return x > 0 && l && x > l / 2 ? l : x < 0 && r && -x > r / 2 ? -r : 0;
}
export const clampX = (x: number, left: number, right: number) => Math.max(-right * ACTION_W, Math.min(left * ACTION_W, x));
export const pullX = (dx: number) => Math.max(0, Math.min(REPLY_AT + 16, dx));
export const cancels = (startX: number, x: number) => startX - x >= CANCEL_AT;
