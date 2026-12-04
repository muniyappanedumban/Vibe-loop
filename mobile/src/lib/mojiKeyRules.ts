/** Emoji keyboard: recent and favourite drawn emojis, and which packs it shows. Pure: test/mojiText.test.ts.
 *  A key is the pack letter and the number: "v42" is VibeMoji 42, "b7" BubbleMoji 7. */
import type { MojiPack } from './mojiText';
export const MAX_RECENT = 32, MAX_KEY_FAVS = 40;
export const PACKS: MojiPack[] = ['vibe', 'bubble'];
export const keyOf = (pack: MojiPack, id: number) => (pack === 'vibe' ? 'v' : 'b') + id;
export function fromKey(k: unknown): { pack: MojiPack; id: number } | null {
  const m = typeof k === 'string' ? /^([vb])([1-9]\d{0,3})$/.exec(k) : null; const id = m ? Number(m[2]) : 0;
  return m && id <= 1000 ? { pack: m[1] === 'v' ? 'vibe' : 'bubble', id } : null;
}
export const cleanKeys = (v: unknown, max: number): string[] => [...new Set(Array.isArray(v) ? v.filter(k => fromKey(k)) as string[] : [])].slice(0, max);
/** Used one goes first; the list keeps its length. */
export const useKey = (l: string[], k: string): string[] => [k, ...l.filter(x => x !== k)].slice(0, MAX_RECENT);
/** Newest first; a full list keeps what it has. */
export const toggleKey = (l: string[], k: string): string[] => (l.includes(k) ? l.filter(x => x !== k) : l.length >= MAX_KEY_FAVS ? l : [k, ...l]);

/** The packs staff left on (GET /app-config emojiKeyboard.packs). Missing or unreadable: both; an empty list also means both,
 *  as a keyboard with nothing in it can't be used (switch the keyboard off instead). */
export function shownPacks(v: unknown): MojiPack[] {
  const l = Array.isArray(v) ? PACKS.filter(p => v.includes(p)) : [];
  return l.length ? l : PACKS;
}
/** The app's own pack first: VibeMoji in Glow, BubbleMoji in Hush. */
export const packOrder = (packs: MojiPack[], hush: boolean): MojiPack[] => [...packs].sort((a, b) => Number(hush ? a !== 'bubble' : a !== 'vibe') - Number(hush ? b !== 'bubble' : b !== 'vibe'));
