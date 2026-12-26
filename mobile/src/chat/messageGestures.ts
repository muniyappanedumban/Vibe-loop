// Double tap a message for a heart, pull it to reply (owner, 15 Dec; features.chatDoubleTap and chatPullReply, OFF; own switch in Hush settings).
// Pure: test/messageGestures.test.ts.
import { DOUBLE_TAP_MS, isDoubleTap } from '../lib/doubleTap';

type M = { kind: string; deleted?: boolean; pending?: boolean; /** only on this phone (secret chat) */ onPhone?: boolean; reactions?: { by: string }[] };
/** Only adds: somebody who reacted already keeps what they chose. */
export const heartable = (m: M) => !m.deleted && !m.pending && !m.onPhone && m.kind !== 'system' && !(m.reactions ?? []).some(r => r.by === 'me');
export const gestureOn = (admin: unknown, own: boolean | undefined) => admin === true && own !== false;

/** One list, one finger: a second tap on the SAME message inside the window is a double tap; a single tap acts when the window has passed. */
export function tapper(later: (f: () => void, ms: number) => unknown = setTimeout, stop: (t: any) => void = clearTimeout, now: () => number = Date.now) {
  let id = '', at = 0, wait: unknown = null;
  return (key: string, single: (() => void) | undefined, double: () => void) => {
    const t = now();
    if (key === id && isDoubleTap(t, at)) { if (wait) stop(wait); wait = null; id = ''; at = 0; double(); return; }
    if (wait && key === id) stop(wait);
    id = key; at = t; wait = single ? later(() => { wait = null; single(); }, DOUBLE_TAP_MS) : null;
  };
}
