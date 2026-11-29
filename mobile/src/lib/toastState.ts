/** One toast on a screen at a time. A newer message restarts the clock, so an older one's timer can't hide it. */
export function toastClock<M>(show: (m: M | null) => void, ms = 2600, timers: { set: (f: () => void, ms: number) => unknown; clear: (t: any) => void } = { set: setTimeout, clear: clearTimeout }) {
  let t: unknown;
  return {
    show(m: M) { if (t !== undefined) timers.clear(t); show(m); t = timers.set(() => { t = undefined; show(null); }, ms); },
    stop() { if (t !== undefined) timers.clear(t); t = undefined; },   // the screen has gone: nothing may be set on it
  };
}
