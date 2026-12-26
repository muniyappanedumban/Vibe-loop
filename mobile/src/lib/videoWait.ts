// What a person sees while a video is not moving: nothing at first (most start at once), then a sign that it is loading, then a way to try again.
export const SPIN_AFTER = 500, ERROR_AFTER = 1500;      // an error waits a moment: the page may already be fetching a fresh address for the same video
export type Wait = { frame: boolean; loading: boolean; failed: boolean; since: number };
export const fresh = (now: number): Wait => ({ frame: false, loading: true, failed: false, since: now });
export type WaitEvent = 'frame' | 'loading' | 'ready' | 'moving' | 'error' | 'again';
export function step(w: Wait, e: WaitEvent, now: number): Wait {
  if (e === 'again') return { ...w, loading: true, failed: false, since: now };
  if (e === 'error') return w.failed ? w : { ...w, loading: false, failed: true, since: now };
  if (e === 'loading') return w.failed || w.loading ? w : { ...w, loading: true, since: now };
  if (e === 'frame') return { ...w, frame: true, loading: false, failed: false };
  return w.frame || e === 'moving' ? { ...w, loading: false, failed: false } : w;      // ready, but no picture yet: still waiting
}
export const look = (w: Wait, now: number, wanted: boolean): 'none' | 'spin' | 'error' =>
  w.failed ? (now - w.since >= ERROR_AFTER ? 'error' : 'spin') : w.loading && wanted && now - w.since >= SPIN_AFTER ? 'spin' : 'none';
