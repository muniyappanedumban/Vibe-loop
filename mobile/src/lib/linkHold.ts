// When an outside link may open, and the one that waits. Pure: the clock and the state of the app are passed in (test/linkHold.test.ts).
import type { Parsed } from './incoming';
import { SENSITIVE, PAYING } from './quietRules';
export type Link = NonNullable<Parsed>;
export type AppState = { online: boolean; route: string | null; call: boolean; covered?: boolean };
const payment = (p: Link) => p.kind === 'open' && p.target.route === 'PaymentResult';
/** Signed out, on a call, or on a screen a link must not cover. A payment return may cover the paying screens, never a call. */
export function linkBlocked(p: Link, s: AppState): boolean {
  if (!s.online || s.call || s.covered) return true;
  const r = s.route ?? ''; return SENSITIVE.has(r) && !(payment(p) && PAYING.has(r));
}
export function linkHold(o: { now: () => number; ttl: number; state: () => AppState; open: (p: Link) => void }) {
  let held: { p: Link; at: number } | null = null;
  const live = () => { if (held && o.now() - held.at >= o.ttl) held = null; return held; };
  return {
    /** Opens now, or waits. A waiting payment return is only replaced by another payment return. */
    offer(p: Link): 'opened' | 'held' | 'dropped' {
      if (!linkBlocked(p, o.state())) { o.open(p); return 'opened'; }
      const h = live(); if (h && payment(h.p) && !payment(p)) return 'dropped';
      held = { p, at: o.now() }; return 'held';
    },
    /** Opens the waiting link if it may open now. Returns whether one is still waiting. */
    check(): boolean {
      const h = live(); if (!h) return false;
      if (linkBlocked(h.p, o.state())) return true;   // asked about the link that would open, not an earlier one
      held = null; o.open(h.p); return false;
    },
  };
}
/** UX lane 1 (linkGone, OFF): the "This isn't available" page for a link whose post or profile is removed or not for this person.
 *  A link that isn't ours ("Not one of our links") stays ignored, as before. Pure: the server's status and words are passed in. */
export function goneStatus(status: number | undefined, message: string | undefined): number | null {
  if (status === 404 && /not one of our links/i.test(message ?? '')) return null;
  return status === 403 || status === 404 || status === 410 ? status : null;
}
