import { opening } from './ownWindow';
/** When the app may register for notifications by itself (push.ts, tested in test/pushTry.test.ts).
 *  14 Dec, owner's realme: on Android the permission question opens a window of its own even when the answer is already yes. Our app goes
 *  to the back and returns, "active" fires, and a registration that had failed asked again at once: the whole app blinked without end. */
export const OK_FOR = 6 * 3600_000, FAILED_WAIT = 30 * 60_000;
export type Try = { of: string | null; at: number; state: 'busy' | 'ok' | 'failed' } | null;
export const mayTry = (last: Try, of: string | null, now: number): boolean =>
  !last || last.of !== of || now - last.at >= (last.state === 'ok' ? OK_FOR : FAILED_WAIT);

type Perm = { granted: boolean; canAskAgain?: boolean };
/** Look first; the phone's window opens only when there is something to answer. */
export async function permitted(api: { getPermissionsAsync: () => Promise<Perm>; requestPermissionsAsync: () => Promise<Perm> }): Promise<boolean> {
  if ((await api.getPermissionsAsync()).granted) return true;
  opening(); return (await api.requestPermissionsAsync()).granted;
}
