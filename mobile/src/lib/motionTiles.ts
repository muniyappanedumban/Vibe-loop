// Motion library previews (R132 screen 23): the server sends a few moments of each movement; this turns them into what Animated needs. Pure.
export type MotionItem = { id: string; name: string; frames: number[][] };
export type MotionGroup = { id: string; name: string; items: MotionItem[] };
/** For one value of every moment: 0 width, 1 height, 2 x, 3 y, 4 turn, 5 how visible. `size` is the tile's side in points. */
export function tracks(frames: number[][], size: number) {
  const at = frames.map((_, i) => i / (frames.length - 1)); const of = (n: number, f: (x: number) => number | string = x => x) => ({ inputRange: at, outputRange: frames.map(m => f(m[n])) as any });
  return { scaleX: of(0), scaleY: of(1), x: of(2, v => (v as number) * size), y: of(3, v => (v as number) * size), turn: of(4, v => `${v}deg`), opacity: of(5) };
}
