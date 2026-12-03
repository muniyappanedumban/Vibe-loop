// Sticker studio (owner doc V2), as plain rules. A sticker is words on a coloured shape and travels as text, [[s:shape.colour.words]], so it is
// sealed like any other message and nothing is uploaded.
export const SHAPES = ['round', 'pill', 'square', 'bubble'] as const;
export const PAINTS = [['#2E1A87', '#FFFFFF'], ['#B3123F', '#FFFFFF'], ['#0B6B57', '#FFFFFF'], ['#FFD54A', '#201A00'], ['#FFFFFF', '#15151C'], ['#15151C', '#FFFFFF']] as const;   // [shape, words]: readable pairs only
export const MAX_WORDS = 24, MAX_MINE = 40;
export type Sticker = { shape: number; paint: number; words: string };
/** One line, no control characters, whole characters only (an emoji is never cut in half). */
export const tidy = (s: string) => Array.from(s.replace(/[\u0000-\u001f\u007f‎‏‪-‮⁦-⁩]+/g, ' ').replace(/[\ud800-\udbff](?![\udc00-\udfff])|(?<![\ud800-\udbff])[\udc00-\udfff]/g, '')).slice(0, MAX_WORDS).join('');
const valid = (s: any): s is Sticker => !!s && Number.isInteger(s.shape) && !!SHAPES[s.shape] && Number.isInteger(s.paint) && !!PAINTS[s.paint] && typeof s.words === 'string' && !!tidy(s.words).trim();
export const customToken = (s: Sticker) => `[[s:${s.shape}.${s.paint}.${encodeURIComponent(tidy(s.words).trim())}]]`;
export function parseCustom(t: string): Sticker | null {
  const m = /^\[\[s:(\d)\.(\d)\.([^\]\s]{1,300})\]\]$/.exec(t.trim()); if (!m) return null;
  try { const s = { shape: +m[1], paint: +m[2], words: tidy(decodeURIComponent(m[3])).trim() }; return valid(s) ? s : null; } catch { return null; }
}
export const cleanMine = (v: unknown): Sticker[] => (Array.isArray(v) ? v.filter(valid).slice(0, MAX_MINE).map(s => ({ shape: s.shape, paint: s.paint, words: tidy(s.words).trim() })) : []);
/** Newest first; the same sticker is kept once. */
export const addMine = (l: Sticker[], s: Sticker) => { const k = customToken(s); return cleanMine([s, ...l.filter(x => customToken(x) !== k)]); };
