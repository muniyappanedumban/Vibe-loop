/** Where a party's video should be now: the last position the server gave, plus the time since, never past the end. */
export function partyPos(b: { pos: number; playing: boolean; at: number }, now: number, duration?: number): number {
  const p = Math.max(0, b.pos + (b.playing ? Math.max(0, now - b.at) / 1000 : 0));
  return duration && duration > 0 ? Math.min(p, duration) : p;
}
export const clock = (sec: number): string => { const s = Math.max(0, Math.floor(sec)); const h = Math.floor(s / 3600), m = Math.floor((s % 3600) / 60); return (h ? `${h}:${String(m).padStart(2, '0')}` : `${m}`) + `:${String(s % 60).padStart(2, '0')}`; };
/** What a touch on the party's video does. 'flip' plays or pauses it for everyone, so only who may steer gets it. */
export function partyTouch(x: { twice: boolean; playing: boolean; steer: boolean; hides: boolean; tapPause: boolean }): 'flip' | 'heart' | 'bars' | null {
  if (x.twice) return x.tapPause && x.steer ? 'flip' : 'heart';
  if (!x.playing && x.steer && (x.hides || x.tapPause)) return 'flip';
  return x.hides ? 'bars' : null;
}
