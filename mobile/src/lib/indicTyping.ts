// R162 typing help for more Indian scripts: Roman letters → Bengali, Gujarati, Gurmukhi, Odia, Telugu, Kannada or Malayalam for the word
// being typed. Same idea as hinglish.ts and tanglish.ts: our own letter rules on the phone, nothing sent anywhere, only a SUGGESTION the person
// taps or ignores. Switch: features.indicTyping === true (OFF by default); the person picks one script in Hush settings. Pure: test/indicTyping.test.ts.
// These seven scripts follow the same order inside Unicode as Devanagari, so one set of rules writes Devanagari and each letter moves to the
// same place in the other block; a short list then mends what a script doesn't have or writes differently.
import { isRomanWord } from './hinglish';

export const SCRIPTS = ['bn', 'gu', 'pa', 'or', 'te', 'kn', 'ml'] as const;
export type Script = typeof SCRIPTS[number];
/** Each script's name in itself: what the picker shows. */
export const SCRIPT_NAMES: Record<Script, string> = { bn: 'বাংলা', gu: 'ગુજરાતી', pa: 'ਪੰਜਾਬੀ', or: 'ଓଡ଼ିଆ', te: 'తెలుగు', kn: 'ಕನ್ನಡ', ml: 'മലയാളം' };
const SHIFT: Record<Script, number> = { bn: 0x80, pa: 0x100, gu: 0x180, or: 0x200, te: 0x300, kn: 0x380, ml: 0x400 };
/** Telugu, Kannada and Malayalam say a final consonant with its vowel unless it is marked: "dil" needs the mark, or it reads "dila". */
const MARK_END = new Set<Script>(['te', 'kn', 'ml']);

const VOWELS: [string, string, string][] = [   // roman, on its own, after a consonant (Devanagari). Longest first.
  ['aa', 'आ', 'ा'], ['ai', 'ऐ', 'ै'], ['au', 'औ', 'ौ'], ['ee', 'ई', 'ी'], ['ii', 'ई', 'ी'], ['oo', 'ऊ', 'ू'], ['uu', 'ऊ', 'ू'],
  ['a', 'अ', ''], ['e', 'ए', 'े'], ['i', 'इ', 'ि'], ['o', 'ओ', 'ो'], ['u', 'उ', 'ु'],
];
const CONS: [string, string][] = [   // longest first
  ['ksh', 'क्ष'], ['chh', 'छ'], ['shr', 'श्र'],
  ['kh', 'ख'], ['gh', 'घ'], ['ch', 'च'], ['jh', 'झ'], ['th', 'थ'], ['dh', 'ध'], ['ph', 'फ'], ['bh', 'भ'], ['sh', 'श'],
  ['k', 'क'], ['g', 'ग'], ['c', 'क'], ['j', 'ज'], ['t', 'त'], ['d', 'द'], ['n', 'न'], ['p', 'प'], ['f', 'फ'], ['b', 'ब'], ['m', 'म'],
  ['y', 'य'], ['r', 'र'], ['l', 'ल'], ['v', 'व'], ['w', 'व'], ['s', 'स'], ['h', 'ह'], ['z', 'ज'], ['q', 'क'], ['x', 'क्स'],
];
const VIRAMA = '्';

/** One Roman word → Devanagari letters, keeping a final consonant open (no vowel) so each script can close it its own way. */
function devanagari(word: string): { text: string; endsOpen: boolean } {
  const w = word.toLowerCase(); let out = '', i = 0, afterCons = false;
  while (i < w.length) {
    const c = CONS.find(e => w.startsWith(e[0], i));
    if (c) { if (afterCons) out += VIRAMA; out += c[1]; i += c[0].length; afterCons = true; continue; }
    const v = VOWELS.find(e => w.startsWith(e[0], i));
    if (!v) return { text: '', endsOpen: false };   // not a plain Roman word
    out += afterCons ? v[2] : v[1]; i += v[0].length; afterCons = false;
  }
  return { text: out, endsOpen: afterCons };
}

/** The languages' own names, typed in Roman letters: always spelled exactly as in the picker (the letter rules can't tell ḍ from d). */
const NAMES_TYPED: Record<string, Script> = { bangla: 'bn', bengali: 'bn', gujarati: 'gu', punjabi: 'pa', odia: 'or', oriya: 'or', telugu: 'te', kannada: 'kn', malayalam: 'ml' };
/** Letters a block doesn't have, or writes another way, after moving: mended to the usual spelling. */
const MEND: Partial<Record<Script, [string, string][]>> = {
  bn: [['঵', 'ব']],                    // va → ba: Bengali writes v and b alike (ব)
  pa: [['਷', 'ਸ਼'], ['਋', 'ਰਿ']],   // ssa → sha (ਸ਼); there is no ṛ
};
/** Malayalam ends a word in l, n, r, ḷ or ṇ with its own letter (chillu), not with the mark. */
const CHILLU: [string, string][] = [['ല്', 'ൽ'], ['ന്', 'ൻ'], ['ര്', 'ർ'], ['ള്', 'ൾ'], ['ണ്', 'ൺ']];

/** One Roman word → the script, or '' when it isn't a plain Roman word. */
export function byRules(word: string, script: Script): string {
  const named = NAMES_TYPED[word.toLowerCase()]; if (named) return SCRIPT_NAMES[named];
  const d = devanagari(word); if (!d.text) return '';
  if (d.endsOpen && MARK_END.has(script) && d.text.endsWith('म')) { d.text = d.text.slice(0, -1) + '\u0902'; d.endsOpen = false; }   // a final m is the dot: నమస్కారం
  let out = [...d.text + (d.endsOpen && MARK_END.has(script) ? VIRAMA : '')].map(ch => {
    const cp = ch.codePointAt(0)!; return cp >= 0x0900 && cp <= 0x097F ? String.fromCodePoint(cp + SHIFT[script]) : ch;
  }).join('');
  for (const [a, b] of MEND[script] ?? []) out = out.split(a).join(b);
  if (script === 'ml') for (const [a, b] of CHILLU) if (out.endsWith(a)) out = out.slice(0, -a.length) + b;
  return out;
}

/** The suggestion for the word being typed (the last one), or null. */
export function suggest(text: string, script: Script | null | undefined): { from: string; to: string } | null {
  if (!script || !SCRIPTS.includes(script)) return null;
  const m = /([A-Za-z]+)$/.exec(text); if (!m || !isRomanWord(m[1])) return null;
  const to = byRules(m[1], script); return to ? { from: m[1], to } : null;
}
