// vlq #377: one app-wide feed toast (success / error / with Undo) so actions taken from a card that then disappears
// (archive, delete) still show their result. Rendered by <FlashHost /> on the Glow feed.
import { create } from 'zustand';
export type Flash = { id: number; text: string; kind: 'ok' | 'err'; undo?: () => void };
export const useFlash = create<{ cur: Flash | null }>(() => ({ cur: null }));
let n = 0; let timer: any;
export function flash(text: string, kind: 'ok' | 'err' = 'ok', undo?: () => void) {
  const f = { id: ++n, text, kind, undo }; useFlash.setState({ cur: f });
  clearTimeout(timer); timer = setTimeout(() => { if (useFlash.getState().cur?.id === f.id) useFlash.setState({ cur: null }); }, undo ? 5000 : 3000);
}
