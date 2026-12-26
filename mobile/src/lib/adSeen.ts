// When an ad counts (Sponsored.tsx): advertisers pay for these, so only what was really on the screen is reported.
export type AdEvent = 'impression' | 'view' | 'click' | 'complete' | 'skip';

/** At least half of it (or of the window, for something taller) is on the screen. */
export const onScreen = (y: number, h: number, win: number): boolean => h > 0 && Math.min(y + h, win) - Math.max(y, 0) >= Math.min(h, win) / 2;

/** One showing of one ad: shown → impression, 2 s without a break → view, then at most one of complete and skip (videos). */
export class AdSeen {
  private since: number | null = null; private first: number | null = null; private shown = false; private viewed = false; private ended = false; private over = false; private opened = false;
  /** hold: it counts only after so many milliseconds without a break (ads-paid-by-attention, OFF: 0). */
  look(on: boolean, now: number, hold = 0): AdEvent[] {
    const out: AdEvent[] = [];
    if (!on) { this.since = null; return out; }
    if (this.since === null) this.since = now; this.first ??= now;
    if (!this.shown && now - this.since >= hold) { this.shown = true; out.push('impression'); }
    if (this.shown && !this.viewed && now - this.since >= 2000) { this.viewed = true; out.push('view'); if (this.ended) out.push(...this.end()); }
    return out;
  }
  /** Milliseconds since it first came up; 0 = it was not seen yet. */
  age(now: number): number { return this.first === null ? 0 : now - this.first; }
  /** The video reached its end. The server wants the view first, so a very short video waits for it. */
  end(): AdEvent[] { this.ended = true; if (!this.viewed || this.over) return []; this.over = true; return ['complete']; }
  /** The viewer moved on from a full-screen video. Opening the advertiser's link isn't a skip. */
  leave(): AdEvent[] { if (!this.shown || this.ended || this.over || this.opened) return []; this.over = true; return ['skip']; }
  /** A tap proves it was on the screen, also before the next look: the server counts a click without an impression, or a second one, as invalid traffic. */
  clicked(): AdEvent[] { if (this.opened) return []; this.opened = true; if (this.shown) return ['click']; this.shown = true; return ['impression', 'click']; }
  /** The server did not count the showing (the phone's seconds were older than the admin's, or the tap was a slip): it is reported again when the ad stays. */
  notShown(): void { this.shown = false; this.viewed = false; this.since = null; }
  /** The tap was a slip of the finger: the next one counts. */
  notMeant(): void { this.opened = false; }
}

const kept = new WeakMap<object, AdSeen>();
/** One ad is reported once, also when its page is built again (a swipe back, another tab): the server counts a repeat as invalid traffic. A new 2 seconds starts. */
export function seenOf(ad: object | null): AdSeen {
  if (!ad) return new AdSeen();
  let s = kept.get(ad); if (!s) kept.set(ad, (s = new AdSeen())); s.look(false, 0); return s;
}
