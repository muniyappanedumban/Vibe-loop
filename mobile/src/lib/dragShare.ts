// Drag to share (CALLS_15DEC #25): which friend the finger is over, and who stands in the row. Pure, so node:test covers it.
export type Spot = { id: string; x: number; y: number; w: number; h: number };
const ROOM = 8;      // a little outside the picture still counts
export const overSpot = (spots: readonly Spot[], x: number, y: number): string | null => spots.find(s => s.w > 0 && x >= s.x - ROOM && x <= s.x + s.w + ROOM && y >= s.y - ROOM && y <= s.y + s.h + ROOM)?.id ?? null;
/** The newest chats first, as the list below them; four fit on a phone. */
export const dropRow = <T,>(convs: readonly T[], most = 4): T[] => convs.slice(0, most);
