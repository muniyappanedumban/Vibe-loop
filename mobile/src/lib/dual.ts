// Dual camera (features.dualCamera, OFF): a photo from the back camera, then one from the front, shown as one picture.
// Both are ordinary photos of the Drop; canvas.dual only says how to show them. The pair goes to Create through memory,
// once (as liveShot.ts does), never through the route, where a link could name any file.
export type Pair = [string, string];
let waiting: Pair | null = null;
export const handPair = (p: Pair) => { waiting = p; };
export const takePair = (): Pair | null => { const p = waiting; waiting = null; return p; };

/** Still exactly the two photos that were taken, in that order? Anything added, removed, replaced or moved makes it an ordinary Drop. */
export const stillPair = (pair: Pair | null, items: { file: { uri: string } }[]): boolean => !!pair && items.length === 2 && items[0].file.uri === pair[0] && items[1].file.uri === pair[1];

/** A viewer shows it as one picture only when it is two photos. */
export const isDual = (canvas: any, media?: { kind: string }[] | null): boolean => dualLayout(canvas, media) !== null;
/** How: one in the other's corner, next to each other, or one above the other. Anything unknown is an ordinary Drop of two photos. */
export type DualLayout = 'corner' | 'side' | 'stack' | 'slider';   // slider: before and after, a line to drag (beforeAfter, OFF; post_extras.py)
export const dualLayout = (canvas: any, media?: { kind: string }[] | null): DualLayout | null => {
  if (media?.length !== 2 || !media.every(m => m.kind === 'image')) return null;
  if ((canvas as any)?.__layout === 'beforeAfter') return 'slider';
  const d = canvas?.dual; return d === true ? 'corner' : d === 'side' || d === 'stack' ? d : null;
};

/** Resolves when the turned camera says it is ready, or after `max` ms: not every phone says so. */
export class CameraReady {
  private done: (() => void) | null = null;
  ready() { this.done?.(); }
  wait(max = 1500): Promise<void> { return new Promise(r => { const t = setTimeout(() => { this.done = null; r(); }, max); this.done = () => { clearTimeout(t); this.done = null; r(); }; }); }
}
