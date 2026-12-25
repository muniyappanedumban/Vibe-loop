// UX 42: one keyboard rule for every admin dialog. Pure; test/focusTrap.test.ts. The screen part is Dialog.tsx.
/** What can take keyboard focus inside a dialog. */
export const FOCUSABLE = 'a[href], button:not([disabled]), input:not([disabled]):not([type="hidden"]), select:not([disabled]), textarea:not([disabled]), [tabindex]:not([tabindex="-1"]), summary';

/** Where Tab goes inside a dialog with `n` focusable things when `at` has focus (-1: the dialog itself or something outside).
 *  null: the browser's own step is right (it stays inside). -1: nothing to focus, keep it on the dialog. */
export function nextInTrap(n: number, at: number, back: boolean): number | null {
  if (n <= 0) return -1;
  if (at < 0) return back ? n - 1 : 0;
  if (!back && at === n - 1) return 0;
  if (back && at === 0) return n - 1;
  return null;
}
