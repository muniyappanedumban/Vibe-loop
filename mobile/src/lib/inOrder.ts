// A competition's referee sees every event, in order: the next one goes when the last has been accepted.
import type { Live, Talk } from './useGameLink';

/** Sends the oldest waiting event. True: go on with the next one now. False: nothing to do, or no answer (try again later). */
export async function sendOldest(from: { current: Talk }, tick: (m: Live) => Promise<unknown>, refused: (m: Live, later: Live[]) => void): Promise<boolean> {
  const m = from.current.wait?.[0]; if (!m) return false; const first = () => from.current.wait?.[0] === m;   // false once the other phone's event has come in between
  try { await tick(m); if (first()) from.current = { ...from.current, wait: from.current.wait!.slice(1) }; return true; }
  catch (e: any) {
    if (!first()) return true;
    if (e?.status === 422) { const later = from.current.wait!.slice(1); from.current = { ...from.current, held: null, wait: [] }; refused(m, later); return true; }
    if (e?.status === 409) from.current = { n: m.n - 1, held: null };   // the other phone was first: its event comes again
    return false;
  }
}
