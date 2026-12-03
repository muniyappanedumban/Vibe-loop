// H13: three quick taps close together (features.vaultTap). Pure: the caller decides what counts as a tap.
export const TAPS = 3, WITHIN_MS = 700, NEAR = 60;
export function tripleTap(now: () => number = Date.now) {
  let seen: { at: number; x: number; y: number }[] = [];
  return (x: number, y: number): boolean => {
    const at = now(); seen = [...seen.filter(t => at - t.at <= WITHIN_MS && Math.hypot(t.x - x, t.y - y) <= NEAR), { at, x, y }];
    if (seen.length < TAPS) return false; seen = []; return true;
  };
}
/** On the web a text box lets the touch through, and three clicks there select its text (vibeloop9). A phone's text box takes the touch itself; its target has no closest(). */
export const inTextBox = (target: any): boolean => typeof target?.closest === 'function' && !!target.closest('input, textarea, select, [contenteditable="true"]');
