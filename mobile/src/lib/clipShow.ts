// Small rules of a playing video (components/VideoClip), without React, so that they can be tested.
type Cap = { at: number; until?: number };
/** The caption at second t: the newest one that has begun. One with an end of its own (a hook) goes again then. */
export function capAt<C extends Cap>(caps: readonly C[], t: number): C | undefined {
  let got: C | undefined; for (const c of caps) if (c.at <= t && (!got || c.at > got.at)) got = c;
  return got && !(typeof got.until === 'number' && t >= got.until) ? got : undefined;
}
/** The player is asked for its second five times a second. The clip is drawn again only when a person would see a difference: the bar moves every time, without it only another caption counts. `shown` = the second of the last drawing. */
export const drawAgain = (caps: readonly Cap[], shown: number, now: number, bar: boolean): boolean => (bar ? shown !== now : capAt(caps, shown) !== capAt(caps, now));
/** Does it run by itself from one look to the next? A jump (somebody moved the bar, the start of a trim) isn't running. */
export const running = (was: number, now: number): boolean => now - was > 0.05 && now - was < 1.5;
/** Seconds to fetch ahead. The video being watched gets the line: it starts after one second of it, and after a stop it waits for two. The one before and after fetch only what a start needs. On an iPhone 0 = the phone decides. */
export const ahead = (watched: boolean, ran: boolean, ios: boolean) => (watched ? { preferredForwardBufferDuration: ios ? 0 : 20, minBufferForPlayback: ran ? 2 : 1 } : { preferredForwardBufferDuration: 4, minBufferForPlayback: 1 });
/** Where a video was when another page came over it. */
export type Spot = { uri: string; at: number };
/** The second it goes on from when the page is back; null = from its start (another video, or it had hardly begun). */
export const goOnAt = (s: Spot | null | undefined, uri: string): number | null => (s && s.uri === uri && s.at > 0.5 ? s.at : null);
