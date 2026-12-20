/** The words, poll and stickers of a Story start 30% down the screen. They move up when the rows under them (comments, Repost, reply) would lie over them.
 *  up: how far. tight: there is no room even at the top, so the two newest comments are folded into their button. */
export const STORY_START = 0.3;
export function storyRoom(p: { screen: number; top: number; bottom: number; middle: number; rows: number }): { up: number; tight: boolean } {
  if (!p.screen || !p.middle || !p.rows) return { up: 0, tight: false };
  const start = p.screen * STORY_START, need = start + p.middle + 12 - (p.screen - p.bottom - p.rows), most = Math.max(0, start - p.top);
  return { up: Math.round(Math.max(0, Math.min(need, most))), tight: need > most };
}

/** How long a Story shows, in seconds: a picture 5 s; a video its own length (unknown yet: 15 s), at most 60 s. */
export function storySecs(videoLen: number): number {
  if (!(videoLen > 0)) return videoLen === 0 ? 5 : 15;
  return Math.min(60, Math.max(3, videoLen));
}
