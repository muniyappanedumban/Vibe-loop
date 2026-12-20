// vlq #377: one app-wide feed toast (success / error / with Undo) so actions taken from a card that then disappears
// (archive, delete) still show their result. Rendered by <FlashHost /> once, at the top of the app (App.tsx), so every page shows it.
import { create } from 'zustand';
import type { Removed } from './postActions';
/** Own Drops taken off the screen this session; `tick` asks the feed to reload after one comes back. */
export const useRemoved = create<{ map: Removed; tick: number }>(() => ({ map: {}, tick: 0 }));
export type Flash = { id: number; text: string; kind: 'ok' | 'err'; undo?: () => void; label?: string };      // label: the button's word when it is not Undo
export const useFlash = create<{ cur: Flash | null }>(() => ({ cur: null }));
let n = 0; let timer: any;
export function flash(text: string, kind: 'ok' | 'err' = 'ok', undo?: () => void, label?: string) {
  const f = { id: ++n, text, kind, undo, label }; useFlash.setState({ cur: f });
  clearTimeout(timer); timer = setTimeout(() => { if (useFlash.getState().cur?.id === f.id) useFlash.setState({ cur: null }); }, label ? 8000 : undo ? 5000 : 3000);
}
