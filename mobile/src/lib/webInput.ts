// The web app on a computer (26 Dec 2026): what a wheel, a key and a mouse mean there. Plain rules without a browser; tested in test/webInput.test.ts.

/** The person is writing: keys belong to the text. */
export const typing = (el: any) => !!el && (el.isContentEditable || ['INPUT', 'TEXTAREA', 'SELECT'].includes(String(el.tagName)));

export type Push = { sum: number; last: number; moved: number; was: number };
export const REST: Push = { sum: 0, last: 0, moved: 0, was: 0 };
const QUIET = 160, AGAIN = 450, ENOUGH = 10, NOTCH = 50;
/** One event of the wheel: the new state, and how many videos to go (-1, 0 or 1). The Videos page rests only on whole pages, so one notch (100 of 800 points) fell back to the
 *  same video. One push is one video. A trackpad goes on sending smaller and smaller steps after the fingers have left it: that is still the same push. */
export function push(s: Push, dy: number, now: number): [Push, -1 | 0 | 1] {
  const size = Math.abs(dy), was = Math.abs(s.was);
  const fresh = now - s.last > QUIET || (size >= 4 && dy * s.was < 0) || (s.moved > 0 && now - s.moved >= AGAIN && (size > was + 8 || (size >= NOTCH && size === was)));
  if (!fresh && s.moved > 0) return [{ sum: 0, last: now, moved: s.moved, was: dy }, 0];
  const sum = (fresh ? 0 : s.sum) + dy; if (Math.abs(sum) < ENOUGH) return [{ sum, last: now, moved: 0, was: dy }, 0];
  return [{ sum: 0, last: now, moved: now, was: dy }, sum > 0 ? 1 : -1];
}

/** What a key does on the Videos page; null = not a key of this page. */
export function videoKey(k: string): 'next' | 'back' | 'flip' | 'sound' | null {
  switch (k) { case 'ArrowDown': case 'PageDown': return 'next'; case 'ArrowUp': case 'PageUp': return 'back'; case ' ': return 'flip'; case 'm': case 'M': return 'sound'; default: return null; }
}

/** A row that runs sideways: is there more to the left, is there more to the right. */
export const more = (left: number, seen: number, all: number): [boolean, boolean] => (all <= seen + 8 ? [false, false] : [left > 4, left < all - seen - 4]);

/** The name on the browser's tab: LoopVib and how many messages wait. Never a chat's or a person's name, and never the app's inner word for a page ("ChatSearch", "CallLog" stood there):
 *  the tab and the browser's history can be read by others. */
export const tabName = (waiting: number) => (waiting > 0 ? `(${waiting > 99 ? '99+' : waiting}) LoopVib` : 'LoopVib');

/** Enter on a computer sends, Shift + Enter begins a new line. While a word is still being put together (Tamil, Hindi, Japanese keyboards) Enter belongs to the word. */
export const enterSends = (e: { key?: string; shiftKey?: boolean; ctrlKey?: boolean; altKey?: boolean; metaKey?: boolean; isComposing?: boolean; keyCode?: number }) =>
  e.key === 'Enter' && !e.shiftKey && !e.ctrlKey && !e.altKey && !e.metaKey && !e.isComposing && e.keyCode !== 229;

/** "Not now" to the question about notices counts for 30 days in this browser. */
export const askAgain = (saidNoAt: number, now: number) => !(saidNoAt > 0) || now - saidNoAt > 30 * 86_400_000;
