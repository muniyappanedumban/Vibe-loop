// Which feed cards are on the screen. Only those play; cards within one screen of it get their video ready; the rest hold no player.
export type Place = 'here' | 'near' | 'far';
export type Box = { y: number; h: number };
export function placeOf(b: Box | undefined, y: number, vh: number): Place {
  if (!b) return 'far';
  if (b.y < y + vh && b.y + b.h > y) return 'here';
  return b.y < y + 2 * vh && b.y + b.h > y - vh ? 'near' : 'far';
}
/** Chat rows keep more room than feed cards: people fling through a chat. */
export const close = (b: Box | undefined, y: number, vh: number) => !b || (b.y < y + 4 * vh && b.y + b.h > y - 3 * vh);
/** One per feed. Only the cards whose place changed are drawn again. */
export function nearScreen(vh: number) {
  let y = 0, looking = true; const subs = new Set<() => void>(); const tell = () => subs.forEach(f => f());
  return {
    boxes: {} as Record<string, Box>,
    box(id: string, b: Box) { this.boxes[id] = b; tell(); },
    scroll(to: number, h: number) { y = to; vh = h || vh; tell(); },
    look(on: boolean) { if (looking !== on) { looking = on; tell(); } },
    of(id: string): Place { const p = placeOf(this.boxes[id], y, vh); return p === 'here' && !looking ? 'near' : p; },
    close(id: string) { return close(this.boxes[id], y, vh); },
    sub: (f: () => void) => { subs.add(f); return () => { subs.delete(f); }; },
  };
}
/** Runs at once, then at most once in `ms`; what is asked in between runs once at the end. */
export function atMost(fn: () => void, ms: number) {
  let t: any = null, again = false;
  const run = () => { fn(); t = setTimeout(() => { t = null; if (again) { again = false; run(); } }, ms); };
  return () => { if (t) again = true; else run(); };
}
/** The same things in the same order: what a row is drawn from has not changed. */
export const sameOn = (a: readonly unknown[], b: readonly unknown[]): boolean => a.length === b.length && a.every((x, i) => Object.is(x, b[i]));
