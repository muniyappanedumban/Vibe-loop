// Captions being made on the server (vibeloop3's read of 70ca962d1): asking again must never wipe what the person typed, nor hide the card when one answer is lost.
export type Row = { text: string; at: string }; export type Cap = { status: string; error?: string | null; captions: any[] };
export const rowsOf = (d: { captions?: any[] }): Row[] => (d.captions ?? []).map(c => ({ text: c.text, at: String(c.at ?? 0) }));
/** edited: the person changed a line since the last read or save. Their lines stay; what came in is offered (`made`) instead of put in their place. */
export function tookCaptions(rows: Row[], edited: boolean, r: Cap): { rows: Row[]; made: Row[] | null } {
  const got = rowsOf(r); if (!edited) return { rows: got, made: null };
  return { rows, made: r.status === 'done' && got.length ? got : null };
}
/** No answer: what is shown stays, as a new object, so the next try is set off. Nothing was shown yet: still nothing. */
export const lostAnswer = (d: Cap | null): Cap | null => (d ? { ...d } : null);
