// When an ad counts (Sponsored.tsx): advertisers pay for these, so only what was really on the screen is reported.
export type AdEvent = 'impression' | 'view' | 'click' | 'complete' | 'skip';

/** At least half of it (or of the window, for something taller) is on the screen. */
export const onScreen = (y: number, h: number, win: number): boolean => h > 0 && Math.min(y + h, win) - Math.max(y, 0) >= Math.min(h, win) / 2;

/** One showing of one ad: shown → impression, 2 s without a break → view, then at most one of complete and skip (videos). */
export class AdSeen {
  private since: number | null = null; private shown = false; private viewed = false; private ended = false; private over = false; private opened = false;
  look(on: boolean, now: number): AdEvent[] {
    const out: AdEvent[] = [];
    if (!on) { this.since = null; return out; }
    if (this.since === null) this.since = now;
    if (!this.shown) { this.shown = true; out.push('impression'); }
    if (!this.viewed && now - this.since >= 2000) { this.viewed = true; out.push('view'); if (this.ended) out.push(...this.end()); }
    return out;
  }
  /** The video reached its end. The server wants the view first, so a very short video waits for it. */
  end(): AdEvent[] { this.ended = true; if (!this.viewed || this.over) return []; this.over = true; return ['complete']; }
  /** The viewer moved on from a full-screen video. Opening the advertiser's link isn't a skip. */
  leave(): AdEvent[] { if (!this.shown || this.ended || this.over || this.opened) return []; this.over = true; return ['skip']; }
  clicked() { this.opened = true; }
}
