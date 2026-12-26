// The rule of lib/unsaved.ts useOpenFormGuard without anything drawn, so it is tested in node.
/** A form held in one state value (null or undefined while it is closed): changed once it differs from how it opened.
 *  `was` keeps the opening copy between renders; pure, so it is tested in node (test/unsavedForm.test.ts). */
export function formChanged(was: { current: string | null }, form: unknown): boolean {
  const now = form == null ? null : JSON.stringify(form);
  if (now === null) { was.current = null; return false; }
  if (was.current === null) was.current = now;
  return now !== was.current;
}
