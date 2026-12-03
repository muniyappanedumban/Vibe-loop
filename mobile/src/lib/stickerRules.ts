// Sticker studio (owner doc V2), as plain rules. A sticker is words on a coloured shape and travels as text, [[s:shape.colour.words]], so it is
// sealed like any other message and nothing is uploaded. The words stay readable (only % and ] are escaped), so word filters, reports and search see them.
import type { ArtKey } from './layers';
export const SHAPES = ['round', 'pill', 'square', 'bubble', 'road', 'beach', 'hills', 'party', 'lamps'] as const;
/** Shapes 4 and up are scenes: a drawing above the words (R150). Offered with features.magicLooks, drawn for everyone. */
export const SCENES: Partial<Record<(typeof SHAPES)[number], ArtKey>> = { road: 'auto', beach: 'palm', hills: 'hills', party: 'elephant', lamps: 'diya' };
export const PAINTS = [['#2E1A87', '#FFFFFF'], ['#B3123F', '#FFFFFF'], ['#0B6B57', '#FFFFFF'], ['#FFD54A', '#201A00'], ['#FFFFFF', '#15151C'], ['#15151C', '#FFFFFF']] as const;   // [shape, words]: readable pairs only
export const MAX_WORDS = 24, MAX_MINE = 40;
export type Sticker = { shape: number; paint: number; words: string };
/** One line, no control characters, whole characters only (an emoji is never cut in half). */
export const tidy = (s: string) => Array.from(s.replace(/[­ᅟᅠ​⁠ㅤ﻿]/g, '').replace(/[\u0000-\u001f\u007f‎‏‪-‮⁦-⁩]+/g, ' ').replace(/[\ud800-\udbff](?![\udc00-\udfff])|(?<![\ud800-\udbff])[\udc00-\udfff]/g, '')).slice(0, MAX_WORDS).join('');
export const valid = (s: any): s is Sticker => !!s && Number.isInteger(s.shape) && !!SHAPES[s.shape] && Number.isInteger(s.paint) && !!PAINTS[s.paint] && typeof s.words === 'string' && /[^\s‌‍]/.test(tidy(s.words));   // U+200C/D stay: Indian scripts and emoji need them
export const customToken = (s: Sticker) => `[[s:${s.shape}.${s.paint}.${tidy(s.words).trim().replace(/%/g, '%25').replace(/]/g, '%5D')}]]`;
export function parseCustom(t: string): Sticker | null {
  const m = /^\[\[s:(\d)\.(\d)\.([^\]]{1,100})\]\]$/.exec(t.trim()); if (!m) return null;
  const s = { shape: +m[1], paint: +m[2], words: tidy(m[3].replace(/%(25|5D)/g, (_, x) => (x === '25' ? '%' : ']'))).trim() }; return valid(s) ? s : null;
}
export const cleanMine = (v: unknown): Sticker[] => (Array.isArray(v) ? v.filter(valid).slice(0, MAX_MINE).map(s => ({ shape: s.shape, paint: s.paint, words: tidy(s.words).trim() })) : []);
/** Newest first; the same sticker is kept once. */
export const addMine = (l: Sticker[], s: Sticker) => { const k = customToken(s); return cleanMine([s, ...l.filter(x => customToken(x) !== k)]); };
/** Letter size as a share of the sticker, so the longest word fits on one line (a pill has one line for all of it). */
export const wordSize = (words: string, oneLine: boolean) => Math.min(0.17, 1.15 / Math.max(1, ...(oneLine ? [words] : words.split(/\s+/)).map(w => [...w].length)));
