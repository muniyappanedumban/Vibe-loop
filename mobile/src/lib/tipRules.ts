// The name of a button that shows only a picture (features.buttonTips). Pure, tested in test/buttonTips.test.ts.
/** Where the small box stands: over the button, below it when there is no room, and never outside the window. */
export function tipSpot(b: { left: number; top: number; width: number; height: number }, tip: { w: number; h: number }, win: { w: number; h: number }, gap = 8): { left: number; top: number } {
  const over = b.top - tip.h - gap, top = over >= gap ? over : Math.min(b.top + b.height + gap, win.h - tip.h - gap); return { left: Math.round(Math.max(gap, Math.min(win.w - tip.w - gap, b.left + b.width / 2 - tip.w / 2))), top: Math.round(Math.max(gap, top)) };
}
/** Only a button whose name cannot be read on it needs a tip; a very long name is a sentence for the screen reader. */
export const needsTip = (name: string | null | undefined, words: string | null | undefined): string | null => { const n = (name ?? '').trim(); return n && n.length <= 60 && !/\p{L}[\p{L}\p{M}]/u.test(words ?? '') ? n : null; };
