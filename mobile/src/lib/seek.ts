// The seek bar's maths. Times are source seconds inside the author's trim. Pure, so every edge is tested.
export const STEP_S = 5, END_GAP_S = 0.1, SETTLE_MS = 1000, NEAR_S = 0.6;
export type Range = { a: number; b: number };
const fin = (n: unknown): n is number => typeof n === 'number' && Number.isFinite(n);
/** What may be played: the trim if there is one, else the whole clip. null until the length is known (0, NaN, Infinity): no bar then. */
export function range(duration: unknown, trimStart?: number, trimEnd?: number): Range | null {
  if (!fin(duration) || duration <= 0) return null;
  const a = fin(trimStart) ? Math.max(0, trimStart) : 0, cut = fin(trimEnd) && trimEnd > a;
  const b = cut ? Math.min(trimEnd as number, duration) : duration, from = cut || a < duration ? a : 0;
  return b - from > END_GAP_S ? { a: from, b } : null;
}
/** Never outside the trim, and never on its last instant (that would fight the loop back to the start). */
export const clampTo = (r: Range, t: number) => Math.max(r.a, Math.min(r.b - END_GAP_S, fin(t) ? t : r.a));
export const frac = (r: Range, t: number) => Math.max(0, Math.min(1, ((fin(t) ? t : r.a) - r.a) / (r.b - r.a)));
/** A touch on the bar → a time. Left to right always, also in right-to-left layouts. */
export const timeAt = (r: Range, x: number, width: number) => clampTo(r, r.a + (width > 0 ? Math.max(0, Math.min(1, x / width)) : 0) * (r.b - r.a));
export const stepBy = (r: Range, t: number, dir: 1 | -1) => clampTo(r, t + dir * STEP_S);
/** After letting go, the player still reports the old place for a moment: keep the target until it is near, or 1 s. */
export const settled = (target: number, reported: number, sinceMs: number) => sinceMs >= SETTLE_MS || Math.abs(reported - target) <= NEAR_S;
export const clock = (s: number) => { const n = Math.max(0, Math.floor(fin(s) ? s : 0)), h = Math.floor(n / 3600), m = Math.floor((n % 3600) / 60), x = String(n % 60).padStart(2, '0'); return h ? `${h}:${String(m).padStart(2, '0')}:${x}` : `${m}:${x}`; };
/** What a screen reader hears: while playing it changes every 10 s only, or it would be read out every second. */
export const spoken = (last: number | null, t: number, still: boolean) => (still || last === null || Math.abs(t - last) >= 10 ? t : last);
export const label = (r: Range, t: number) => `${clock(Math.max(r.a, Math.min(r.b, t)) - r.a)} of ${clock(r.b - r.a)}`;

/** The volume button's next step: 100%, 60%, 30%, then 100% again. Silence is the sound button's job. */
export const LEVELS = [1, 0.6, 0.3];
export const nextLevel = (v: number) => LEVELS[(LEVELS.indexOf(v) + 1) % LEVELS.length];

export const QUIET_MS = 2000, BACK_MS = 15_000, BACK_TRIES = 3;
/** #381 sample of one playback. Loading that the person caused (a seek, a pause) is not a stall; a start they paused is not a sample. */
export class PlaySample {
  private t0: number; started = -1; stalls = 0; private dropped = false; private paused = false; private seekAt = -Infinity;
  /** `paused`: it starts while the person has it paused (e.g. coming back to the app): when it plays says nothing about loading. */
  constructor(now: number, paused = false) { this.t0 = now; this.paused = paused; this.dropped = paused; }
  playing(now: number) { if (this.started < 0) this.started = now - this.t0; }
  loading(now: number) { if (this.started >= 0 && !this.paused && now - this.seekAt >= QUIET_MS) this.stalls++; }
  seeked(now: number) { this.seekAt = now; }
  pause(p: boolean) { this.paused = p; if (p && this.started < 0) this.dropped = true; }
  result(): { started: number; stalls: number } | null { return this.dropped || this.started < 0 ? null : { started: this.started, stalls: this.stalls }; }
}
/** What VideoClip and its bar share without drawing: the place last asked for, and the place to return to once a new quality is ready. */
export class SeekLink {
  private target: { t: number; at: number } | null = null; private back: { t: number; at: number; tries: number } | null = null;
  asked(t: number, now: number) { this.target = { t, at: now }; if (this.back) this.back = { t, at: now, tries: 0 }; }
  /** The source is being replaced: go on from the place asked for, if the player isn't there yet. A second switch keeps the first's place. */
  switching(reported: number, now: number): number {
    const k = this.target, from = this.back && now - this.back.at < BACK_MS ? this.back.t : (k && !settled(k.t, reported, now - k.at) ? k.t : reported);
    this.back = { t: fin(from) ? from : 0, at: now, tries: 0 }; return this.back.t;
  }
  /** The player says it can play: the place to set again, or null. Not once only, since the report may still be the old source's; but at most
   *  BACK_TRIES times and BACK_MS long, and never when it is already there (counting what it has played since). */
  ready(duration: unknown, reported: number, now: number, speed = 1): number | null {
    const k = this.back; if (!k) return null; const gone = now - k.at;
    if (gone >= BACK_MS) { this.back = null; return null; }
    if (!fin(duration) || duration <= 0) return null;   // the old or an empty source
    if (reported >= k.t - NEAR_S && reported <= k.t + (gone / 1000) * (speed > 0 ? speed : 1) + NEAR_S) { this.back = null; return null; }
    if (++k.tries >= BACK_TRIES) this.back = null;
    return k.t;
  }
  reset() { this.target = null; this.back = null; }
}
