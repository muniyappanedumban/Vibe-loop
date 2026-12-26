// A tap in the first second an ad is on the screen may be a slip of the finger (ads-slip-of-the-finger, OFF). Such a tap is told to the server only when the person
// is back, or after five seconds: the server then knows whether it was meant, and a business never pays for a slip (backend/app/handy_live.py slip).
export const YOUNG_MS = 1000, AWAY_MS = 5000;
/** What the phone says about one showing: milliseconds on the screen, milliseconds until the person came back, a tap at the edge. Only ever a reason not to charge. */
export type AdMore = { seenMs?: number; stayMs?: number; edge?: boolean; tap?: boolean };      // tap: this showing is told together with the tap on it
/** What the server answers when it did not count something (routes_advertisers.ad_event). */
export const GLANCE = 'only scrolled past', SLIP = 'a tap by mistake';
type Eyes = { here: () => boolean; onChange: (f: () => void) => () => void; now?: () => number };
/** `done` once: the milliseconds after which the person was back on the page of the ad, or null when they stayed away for five seconds or never left. */
export function backSoon({ here, onChange, now = Date.now }: Eyes, done: (ms: number | null) => void): void {
  const at = now(); let left = false, over = false;
  const look = () => { if (over) return; const n = now() - at; if (!here()) left = true; else if (left) return end(n); if (n >= AWAY_MS) end(null); };
  const off = onChange(look), t = setInterval(look, 200);
  function end(ms: number | null) { over = true; clearInterval(t); off(); done(ms !== null && ms < AWAY_MS ? ms : null); }
}
/** Within 24 points of the left or right side, where a thumb lies while scrolling. */
export const atEdge = (x: number | null, width: number): boolean => x !== null && (x < 24 || x > width - 24);
