// Which game sound to play. Pure (test/gameCues.test.ts).
export type Cue = 'move' | 'hit' | 'dice' | 'point' | 'out' | 'win';
/** The last cue whose number went up since `was`; nothing at the start. */
export function rose(was: number[] | null, cues: [Cue, number][]): Cue | null {
  return was ? cues.reduce<Cue | null>((c, [k, n], i) => (n > (was[i] ?? n) ? k : c), null) : null;
}
