/** Mood tokens in the text box (coordinator 26 Dec: people never see code while writing). A token such as ":joy-mango-dots:" shows in the box
 *  as one normal emoji standing in for its mood or icon, followed by invisible variation selectors (U+FE00 to U+FE03, drawn as nothing and kept
 *  with the emoji, as lib/mojiText does for the drawn emojis): U+FE03 as a marker (a drawn emoji's first selector is always U+FE00), 7 base-4
 *  digits for icon flag + id + shade + pattern (5,376 + 7,616 = 12,992 < 4^7), then U+FE00 up to the token's exact length, so a cursor place
 *  means the same in the box and in the text. Only the box ever holds this; what is sent stays the token. A half-deleted one becomes its
 *  normal emoji. Pure; code points are written as numbers (test/noEmoji.test.ts); test/moodBox.test.ts. */
import { ICON_IDS, MOOD_IDS, PATTERN_IDS, readToken, SHADE_IDS, tokenOf, tokenRe, validTok } from './moodSet';

/** The normal emoji the box shows, one per mood and one per icon (each drawn as an emoji by itself, no U+FE0F needed). */
const MOOD_STAND: Record<string, number> = {
  joy: 0x1f604, love: 0x1f60d, calm: 0x1f60c, party: 0x1f973, hype: 0x1f929, cool: 0x1f60e, shy: 0x1f60a, silly: 0x1f61c,
  hush: 0x1f910, sleepy: 0x1f634, dreamy: 0x1f970, sad: 0x1f622, lonely: 0x1f614, angry: 0x1f621, grumpy: 0x1f612, shock: 0x1f631,
  nervous: 0x1f62c, confused: 0x1f615, sick: 0x1f922, bored: 0x1f611, focus: 0x1f9d0, proud: 0x1f60f, thanks: 0x1f64f, mischief: 0x1f608,
};
const ICON_STAND: Record<string, number> = {
  react: 0x1f642, reply: 0x1f519, copy: 0x1f4cb, pin: 0x1f4cc, trash: 0x1f6ae, send: 0x1f4e4, search: 0x1f50d, call: 0x1f4de,
  shield: 0x1f512, attach: 0x1f4ce, close: 0x1f6d1, smile: 0x1f600, menu: 0x1f4d1, palette: 0x1f3a8, mute: 0x1f507, ban: 0x1f6ab,
  check: 0x2705, horn: 0x1f4e2, chart: 0x1f4ca, shuffle: 0x1f500, heart: 0x1f496, big: 0x1f520, chat: 0x1f4ac, ticks: 0x1f44c,
  cursor: 0x1f446, glow: 0x1f31f, blink: 0x1f440, drift: 0x1f343, hush: 0x1f92b, post: 0x1f4f0, slam: 0x1f4a5, pop: 0x1f389,
  shake: 0x1f4f3, ripple: 0x1f30a,
};
export const standIn = (icon: boolean, id: string): string => String.fromCodePoint((icon ? ICON_STAND : MOOD_STAND)[id] ?? 0x1f642);
/** For tests: every id has its own entry. */
export const standInFor = (icon: boolean): Record<string, number> => (icon ? ICON_STAND : MOOD_STAND);

export const BOX_DIGITS = 7;
const VS = 0xfe00, MARK = 0xfe03, S = SHADE_IDS.length, P = PATTERN_IDS.length, MOODS_N = MOOD_IDS.length * S * P, ALL_N = MOODS_N + ICON_IDS.length * S * P;
/** 0 to 5,375 for a mood emoji, 5,376 to 12,991 for an icon; -1 for anything not on the lists. */
export function boxNumber(icon: boolean, id: string, shade: string, pattern: string): number {
  const k = (icon ? ICON_IDS : MOOD_IDS).indexOf(id), sh = SHADE_IDS.indexOf(shade), pt = PATTERN_IDS.indexOf(pattern);
  return k < 0 || sh < 0 || pt < 0 ? -1 : (icon ? MOODS_N : 0) + (k * S + sh) * P + pt;
}
/** The token a number stands for, or null. */
export function boxToken(n: number): string | null {
  if (!Number.isInteger(n) || n < 0 || n >= ALL_N) return null;
  const icon = n >= MOODS_N, k = icon ? n - MOODS_N : n;
  return tokenOf((icon ? ICON_IDS : MOOD_IDS)[Math.floor(k / (S * P))], SHADE_IDS[Math.floor(k / P) % S], PATTERN_IDS[k % P], icon);
}
/** One valid token as the box shows it: exactly as long as the token (or the token itself if it could not fit, never for today's lists). */
export function tokToBox(raw: string): string {
  const t = readToken(raw); if (!t) return raw;
  const n = boxNumber(t.icon, t.id, t.shade, t.pattern); let d = '';
  for (let k = BOX_DIGITS - 1; k >= 0; k--) d += String.fromCharCode(VS + ((n >> (2 * k)) & 3));
  const body = standIn(t.icon, t.id) + String.fromCharCode(MARK) + d;
  return body.length > raw.length ? raw : body + String.fromCharCode(VS).repeat(raw.length - body.length);
}
/** Every valid token of a text in its box form; anything else stays as it is. */
export const moodToBox = (s: string): string => (!s || !s.includes(':') ? s : s.replace(tokenRe(), (raw: string, i?: string, id?: string, shade?: string, pattern?: string) => (validTok(!!i, id!, shade!, pattern!) ? tokToBox(raw) : raw)));

const IN_BOX = /(\p{Extended_Pictographic})\uFE03([\uFE00-\uFE03]*)/gu;
/** The box back to text: each whole one becomes its token again; one that lost a part (half deleted) becomes its normal emoji. */
export const moodFromBox = (s: string): string => (!s || !s.includes('\uFE03') ? s : s.replace(IN_BOX, (all: string, head: string, vs: string) => {
  if (vs.length < BOX_DIGITS || /[^\uFE00]/.test(vs.slice(BOX_DIGITS))) return head;
  let n = 0; for (let k = 0; k < BOX_DIGITS; k++) n = n * 4 + (vs.charCodeAt(k) - VS);
  const tok = boxToken(n); const t = tok ? readToken(tok) : null;
  return t && tok!.length === all.length && standIn(t.icon, t.id) === head ? tok! : head;
}));
