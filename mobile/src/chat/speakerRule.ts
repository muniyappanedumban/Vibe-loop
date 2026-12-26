// R72 active speaker (GroupCall, hush.r72_hush_calls_active_speaker_outline, OFF): who is loudest right now, if anyone is really speaking.
export const SPEAKING = 0.05;   // WebRTC audioLevel 0..1; below this is room noise
export function loudest(levels: [string, number][]): string | null {
  let best: [string, number] | null = null; for (const l of levels) if (l[1] >= SPEAKING && (!best || l[1] > best[1])) best = l;
  return best ? best[0] : null;
}
/** Round table (live engine roundTable, OFF): the same with my own microphone. A level that can't be read is null; then it is not sure that nobody speaks. */
export function tableSpeaker(others: [string, number][], me: string, own: number | null, muted: boolean): { by: string | null; sure: boolean } {
  return { by: loudest(muted || own === null ? others : [...others, [me, own]]), sure: muted || own !== null };
}
