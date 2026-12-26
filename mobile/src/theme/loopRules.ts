// Rules of the LoopVib look (loopLook.ts). Pure (tested).
export type LoopLook = { look: boolean; letters: boolean; script: string; from: string };
const SCRIPTS: Record<string, string> = { hi: 'devanagari', mr: 'devanagari', ne: 'devanagari', sa: 'devanagari', kok: 'devanagari', mai: 'devanagari', brx: 'devanagari', doi: 'devanagari',
  bn: 'bengali', as: 'bengali', ta: 'tamil', te: 'telugu', kn: 'kannada', ml: 'malayalam', gu: 'gujarati', pa: 'gurmukhi', or: 'odia', od: 'odia' };
/** Which letter file a language needs. English letters are in every file; a script Anek does not have keeps the phone's own letters. */
export const scriptOf = (lang: string): string => SCRIPTS[String(lang || '').toLowerCase().split(/[-_]/)[0]] ?? 'latin';
export const LETTER_SCRIPTS = ['latin', ...new Set(Object.values(SCRIPTS))];
/** What is kept on the phone; anything damaged = nothing on. */
export function readLook(v: string | null): LoopLook {
  let o: any = null; try { o = v ? JSON.parse(v) : null; } catch {}
  const script = LETTER_SCRIPTS.includes(o?.script) ? o.script : 'latin', from = typeof o?.from === 'string' && /^https?:\/\/[^"\s)]+$/.test(o.from) ? o.from : '';
  return { look: o?.look === true, letters: o?.letters === true && !!from, script, from };
}
/** The same on screen: the script and address only count while the letters are on. */
export const sameLook = (a: LoopLook, b: LoopLook): boolean => a.look === b.look && a.letters === b.letters && (!a.letters || (a.script === b.script && a.from === b.from));
/** The full colour behind a list line's sign: always the same for the same sign. The dark sign stands on each with more than 7 to 1. */
const TILES = ['#FFB21E', '#FF7AC2', '#8FD3FF', '#B99CFF', '#FF9A6B'] as const;
export const tileOf = (sign: string): string => TILES[[...sign].reduce((a, c) => a + c.charCodeAt(0), 0) % TILES.length]!;
