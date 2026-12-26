// The side buttons of the Videos page: how big they may be so that the column never climbs into the tabs above it.
// full: big buttons with a word under each; tight: small buttons, only numbers under them; dense: small buttons alone (still 44, a full finger's width).
export type RailFit = 'full' | 'tight' | 'dense';
export const RAIL_SMALL = 44, TIGHT_GAP = 8, DENSE_GAP = 2;
/** n buttons in all, `words` of them with a word and `numbers` with a number; room and sizes in points; pad = the panel's own space above and below. */
export function railFit(o: { n: number; words: number; numbers: number; room: number; btn: number; gap: number; pad?: number; fontScale?: number; short?: boolean }): RailFit {
  const line = 4 + 16 * Math.max(1, o.fontScale ?? 1), gaps = Math.max(0, o.n - 1);
  if (!o.short && o.n * o.btn + o.words * line + gaps * o.gap + (o.pad ?? 0) <= o.room) return 'full';
  return o.n * RAIL_SMALL + o.numbers * line + gaps * TIGHT_GAP <= o.room ? 'tight' : 'dense';
}
/** how many of the smallest buttons stand in `room` */
export const railMost = (room: number) => Math.floor((room + DENSE_GAP) / (RAIL_SMALL + DENSE_GAP));
