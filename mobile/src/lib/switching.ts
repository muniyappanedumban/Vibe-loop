/** What must wait for, or run before, a change of account. No imports. */
let running = 0; let waiting: (() => void)[] = [];
/** Something that opens a screen (a tapped notification, a link): at once, or when the change that is running is over, else the home screen would replace it. */
export const afterSwitch = (fn: () => void): void => { if (running) waiting.push(fn); else fn(); };
export async function switching<T>(f: () => Promise<T>): Promise<T> {
  running++;
  try { return await f(); } finally { if (!--running) { const w = waiting; waiting = []; setTimeout(() => w.forEach(fn => { try { fn(); } catch { /* the others still run */ } }), 0); } }
}
/** Runs first when an account signs out, while its connection is still there: a running call says goodbye. */
const enders = new Set<() => void>();
export const onSignOut = (fn: () => void): (() => void) => { enders.add(fn); return () => { enders.delete(fn); }; };
export const signingOut = () => { for (const fn of [...enders]) try { fn(); } catch { /* as above */ } };

/** Closes what the active account has on screen and waits until it is unmounted, BEFORE the account changes: what a screen does while it closes is still
 *  done as its own account, and nothing of it runs afterwards. home: after a switch; out: a sign-out; add: the sign-in screen stays, it goes on by itself. */
export type Closing = 'home' | 'out' | 'add';
export const CLOSE_MS = { ms: 1_000 };
let closer: ((how: Closing) => Promise<void>) | null = null;
export const setCloser = (fn: ((how: Closing) => Promise<void>) | null) => { closer = fn; };
export async function closeScreens(how: Closing): Promise<void> {
  if (!closer) return; let t: any; const late = new Promise<void>(r => { t = setTimeout(r, CLOSE_MS.ms); });   // never holds a sign-out or a switch up for good
  try { await Promise.race([closer(how), late]); } catch { /* it changes anyway: App shows new screens in onLeave too */ } finally { clearTimeout(t); }
}
