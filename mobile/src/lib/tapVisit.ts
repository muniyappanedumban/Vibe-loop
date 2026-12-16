// After a tap on one of our promotions: did the person stay at what it opened? (Promotion Centre, tapResults, OFF.)
// Inside the app: still here five seconds later. A web or store page: the app went to the back soon after the tap and stayed there five seconds.
export const STAY_MS = 5000, LEAVE_MS = 4000;
type State = { on: (f: (s: string) => void) => () => void; now: () => number; wait: (f: () => void, ms: number) => () => void };
export function watchVisit(link: string | null | undefined, e: State, came: () => void): void {
  if (!link) return; const t0 = e.now(); let left = 0, over = false, off = () => {};
  const end = (ok: boolean) => { if (over) return; over = true; off(); stop(); if (ok) came(); };
  const inside = !/^https:/.test(link);
  const stop = e.wait(() => { if (inside) end(true); else if (!left) end(false); }, inside ? STAY_MS : LEAVE_MS);
  off = e.on(s => { if (inside) { if (s !== 'active') end(false); return; }
    if (s !== 'active') { if (!left && e.now() - t0 <= LEAVE_MS) left = e.now(); } else if (left) end(e.now() - left >= STAY_MS); });
}
