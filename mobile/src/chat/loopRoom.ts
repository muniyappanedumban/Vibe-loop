// The shapes of a chat in the LoopVib look (features.loopLook; the owner's newest pattern, hush.tsx): corners 24 with 8 on the speaker's side, a sun edge on
// a quote and on the answer you chose, the writing line as one pill with a round 46 button. Only shapes; the colours come from theme/skyline.ts.
export const SUN = '#FFB21E', ON_SUN = '#1C1200';
type Shapes = Record<string, Record<string, any>>;
const ROOM: Shapes = {
  unread: { minWidth: 24, minHeight: 24, borderRadius: 12, backgroundColor: SUN },
  bub: { paddingHorizontal: 15, paddingVertical: 9, borderRadius: 24 }, them: { borderBottomLeftRadius: 8 }, mine: { borderBottomRightRadius: 8 },
  quote: { borderLeftWidth: 4, borderLeftColor: SUN, backgroundColor: 'transparent', borderRadius: 0, paddingHorizontal: 10 },
  pollOpt: { borderRadius: 22, paddingHorizontal: 15, borderWidth: 2, borderColor: 'transparent' }, pollMine: { borderColor: SUN },
  composer: { borderRadius: 29, padding: 5, gap: 4 }, round: { width: 44, height: 44, borderRadius: 22, marginBottom: 1, backgroundColor: 'transparent' }, send: { width: 46, height: 46, borderRadius: 23 },
  replyBar: { borderRadius: 18, paddingLeft: 14, borderLeftWidth: 4, borderLeftColor: SUN },
};
/** The styles of the room as they were, or in the pattern's shapes. Nothing is left out: every name of `base` is still there. */
export function roomShapes<T extends Shapes>(base: T, loop: boolean): T {
  if (!loop) return base;
  return Object.fromEntries(Object.entries(base).map(([k, v]) => [k, ROOM[k] ? { ...v, ...ROOM[k] } : v])) as T;
}
/** One chat in the list: a face of 54, the row at least 76 high, words 17 / 15 / 13. */
export const LOOP_ROW = { minHeight: 76, gap: 14, face: 54, name: 17, last: 15, at: 13, group: 20 } as const;
/** The three large faces above the list, only when the list is longer than that (else every chat stood there twice). */
export const bigFaces = (rows: number): number => (rows > 3 ? 3 : 0);
/** A call: round keys of 60 on dark glass, the red one 72, your own picture with a white edge at the top right. */
export const LOOP_CALL = { ground: 'rgba(6,10,36,.6)', end: '#D92638', key: { width: 60, height: 60, borderRadius: 30 }, own: { width: 110, height: 148, borderRadius: 26, borderWidth: 3, borderColor: '#fff' } } as const;
