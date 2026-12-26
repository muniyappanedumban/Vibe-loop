/** Drawn emojis inside written text (chat, comments, posts): the emoji keyboard, features.emojiKeyboard (OFF by default).
 *  One drawn emoji is written as a normal emoji followed by invisible Unicode tag letters naming it, and a closing tag:
 *    <normal emoji> TAG(v|b|i) TAG(digits) CANCEL-TAG        v = VibeMoji (Glow), b = BubbleMoji (Hush), i = our icons (lib/mojiIcons), 1 to 1000
 *  That is the Unicode "emoji tag sequence" form, so an older app, the website or another phone shows the normal emoji
 *  and hides the tags, while this app shows the drawn one. The server stores the text as it is. Pure: test/mojiText.test.ts.
 *  Code points are written as numbers, never as emoji characters (test/noEmoji.test.ts). */
import { moodFromBox, moodToBox } from './moodBox';
import { readToken } from './moodSet';

export type MojiPack = 'vibe' | 'bubble' | 'icon';
export type MojiPart = { text: string } | { moji: number; pack: MojiPack; plain: string };

const TAG = 0xe0000, CANCEL = 0xe007f;
const tag = (s: string) => [...s].map(c => String.fromCodePoint(TAG + c.charCodeAt(0))).join('');
const cp = (...n: number[]) => String.fromCodePoint(...n);

/** The normal emoji an older app shows, by mood. Unknown mood: a plain smile. */
const PLAIN: Record<string, string> = {
  // VibeMoji moods
  Joy: cp(0x1f600), Love: cp(0x1f60d), Chill: cp(0x1f60e), Wow: cp(0x1f62e), Feels: cp(0x1f97a), Fierce: cp(0x1f624),
  Silly: cp(0x1f92a), Hype: cp(0x1f929), Calm: cp(0x1f60c), Party: cp(0x1f973),
  // BubbleMoji moods
  Chatty: cp(0x1f4ac), Cheer: cp(0x1f604), Curious: cp(0x1f914), Cozy: cp(0x1f917), Cheeky: cp(0x1f61c),
};
export const plainFor = (category: string | undefined): string => PLAIN[category ?? ''] ?? cp(0x1f642);

/** A normal emoji somebody typed: the moods of ours that go with it. */
export const MOODS_BY_PLAIN: Record<string, string[]> = { ...Object.fromEntries(Object.entries(PLAIN).map(([m, p]) => [p, [m]])),
  [cp(0x1f602)]: ['Silly', 'Cheeky'], [cp(0x1f923)]: ['Silly'], [cp(0x1f60a)]: ['Joy', 'Cheer'], [cp(0x2764)]: ['Love'], [cp(0x1f618)]: ['Love'], [cp(0x1f62d)]: ['Feels'], [cp(0x1f622)]: ['Feels'], [cp(0x1f621)]: ['Fierce'], [cp(0x1f525)]: ['Hype'], [cp(0x1f389)]: ['Party'], [cp(0x1f64f)]: ['Calm', 'Cheer'], [cp(0x1f44d)]: ['Cheer'] };

export const MAX_ID = 1000;
/** The text to put into a message for one drawn emoji. */
export function mojiToText(pack: MojiPack, id: number, category: string | undefined, plain?: string): string {
  if (!Number.isInteger(id) || id < 1 || id > MAX_ID) return '';
  return (plain ?? plainFor(category)) + tag((pack === 'vibe' ? 'v' : pack === 'icon' ? 'i' : 'b') + id) + cp(CANCEL);
}

// A pictograph (with an optional variation selector), then tag v/b, 1-4 tag digits, the cancel tag.
const FIND = /(\p{Extended_Pictographic}️?)([\u{E0062}\u{E0069}\u{E0076}])([\u{E0030}-\u{E0039}]{1,4})\u{E007F}/gu;

/** The phone's own text box draws the tag letters as "?" boxes (iOS 26). There they are written with pairs of variation selectors (U+FE00 to U+FE03), which
 *  are drawn as nothing and belong to the emoji before them. Same length as the tags, so a cursor place means the same in both; only the box ever holds them. */
const VS = 0xfe00, SIGNS = [0x62, 0x69, 0x76, ...Array.from({ length: 10 }, (_, i) => 0x30 + i), 0x7f];
const IN_BOX = /(\p{Extended_Pictographic}\uFE0F?)((?:[\uFE00-\uFE03]{2}){3,6})/gu;
// LoopVib mood tokens (":joy-mango-dots:", features.chatMoodSet, OFF) show in the box as their normal emoji too (lib/moodBox), the same length
// as the token; only while the mood set is on (lib/moodGates tells this file), otherwise a typed token stays as it was typed.
let moodsInBox = false;
export const setMoodBox = (on: boolean) => { moodsInBox = on; };
export const toBox = (s: string): string => (moodsInBox ? moodToBox(s) : s).replace(FIND, (all, plain: string) => plain + [...all.slice(plain.length)].map(c => { const n = SIGNS.indexOf(c.codePointAt(0)! - TAG); return cp(VS + (n >> 2), VS + (n & 3)); }).join(''));
export const fromBox = (s: string): string => moodFromBox(s).replace(IN_BOX, (_all, plain: string, vs: string) => { let t = ''; for (let i = 0; i < vs.length; i += 2) { const n = SIGNS[(vs.charCodeAt(i) - VS) * 4 + vs.charCodeAt(i + 1) - VS]; if (n === undefined) return plain; t += cp(TAG + n); } return plain + t; });

/** Splits text into plain runs and drawn emojis. A sequence that names no drawn emoji (0, above 1000) stays as text. */
export function parseMoji(s: string): MojiPart[] {
  const out: MojiPart[] = []; let at = 0;
  if (!s || !/[\u{E0062}\u{E0069}\u{E0076}]/u.test(s)) return s ? [{ text: s }] : [];
  for (const m of s.matchAll(FIND)) {
    const id = Number([...m[3]].map(c => String.fromCharCode(c.codePointAt(0)! - TAG)).join(''));
    if (id < 1 || id > MAX_ID) continue;
    if (m.index! > at) out.push({ text: s.slice(at, m.index) });
    out.push({ moji: id, pack: m[2].codePointAt(0) === TAG + 0x76 ? 'vibe' : m[2].codePointAt(0) === TAG + 0x69 ? 'icon' : 'bubble', plain: m[1] });
    at = m.index! + m[0].length;
  }
  if (at < s.length) out.push({ text: s.slice(at) });
  return out.reduce<MojiPart[]>((a, p) => { const l = a[a.length - 1]; if ('text' in p && l && 'text' in l) l.text += p.text; else a.push(p); return a; }, []);
}

/** What a person reads when drawn emojis are off: the normal emoji, tags left out (copying, notifications, previews). */
export const plainText = (s: string): string => parseMoji(s).map(p => 'text' in p ? p.text : p.plain).join('');

/** Puts an emoji's text at the cursor; returns the new text and where the cursor goes. */
export function insertAt(text: string, sel: { start: number; end: number } | undefined, add: string): { text: string; cursor: number } {
  const a = Math.max(0, Math.min(sel?.start ?? text.length, text.length)), b = Math.max(a, Math.min(sel?.end ?? a, text.length));
  return { text: text.slice(0, a) + add + text.slice(b), cursor: a + add.length };
}

/** Backspace right after a drawn emoji removes all of it, not one invisible tag; right after a mood token (while those show as emoji), all of it too. */
export function deleteBefore(text: string, cursor: number): { text: string; cursor: number } {
  const c = Math.max(0, Math.min(cursor, text.length)); if (!c) return { text, cursor: 0 };
  for (const m of text.matchAll(FIND)) if (m.index! + m[0].length === c) return { text: text.slice(0, m.index) + text.slice(c), cursor: m.index! };
  const tok = moodsInBox ? /:(?:i_)?[a-z]+-[a-z]+-[a-z]+:$/.exec(text.slice(0, c)) : null;
  if (tok && readToken(tok[0])) return { text: text.slice(0, tok.index) + text.slice(c), cursor: tok.index };
  const prev = [...text.slice(0, c)]; prev.pop(); const head = prev.join('');
  return { text: head + text.slice(c), cursor: head.length };
}
