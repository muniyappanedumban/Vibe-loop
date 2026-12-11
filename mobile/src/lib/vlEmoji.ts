/** R165 VLEmoji (vibeloop7) on top of R166 VibeMarks (vibeloop6 owns the rows, the art, the admin and resolveMark).
 *  Pure, so test/vlEmoji.test.ts runs it under node. VLEmoji's own rules are here:
 *  - state: 'active' draws the active art, and 'inactive' draws light (light doubles as inactive). 'disabled' is passed through.
 *  - the fallback order is art, then moji or icon, then text (resolveMark). Switch features.vibeMarks OFF means today's look.
 *  - pressable: a 44 pt touch target. */
import { resolveMark, type MarkArt, type MarkRow } from './vibemarks';
export type VLState = 'active' | 'inactive' | 'disabled';
export const markState = (s: VLState | undefined): 'active' | 'disabled' | undefined => (s === 'active' || s === 'disabled' ? s : undefined);
export function vlEmojiPlan(marks: Record<string, MarkRow>, id: string, art: Record<string, MarkArt> | null,
  o: { on: unknown; dark: boolean; state?: VLState; hiddenMoji?: unknown; label?: string }) {
  const r = resolveMark(marks, id, art, { on: o.on === true, dark: o.dark, state: markState(o.state), hiddenMoji: o.hiddenMoji });
  return { ...r, label: o.label || r.alt, motion: r.kind === 'text' ? undefined : r.motion };
}
export const MIN_TOUCH = 44;
export const touchPad = (size: number) => Math.max(0, Math.ceil((MIN_TOUCH - size) / 2));
/** The selected look of a pressable VLEmoji, whatever is drawn (art, moji, icon or text): a tinted round ground and an edge
 *  while active, a clear edge otherwise, so the size never jumps. The colours are theme tokens passed in by the component. */
export function selectedLook(state: VLState | undefined, t: { tint: string; edge: string }) {
  const on = state === 'active';
  return { borderRadius: 22, borderWidth: 1.5, borderColor: on ? t.edge : 'transparent', backgroundColor: on ? t.tint : 'transparent', opacity: state === 'disabled' ? 0.5 : 1 };
}
