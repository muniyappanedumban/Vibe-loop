// The reading page's plain rules: paragraphs, pieces short enough for the phone's voice, and the voice a piece needs.
export const paras = (t: string): string[] => t.split(/\n\s*\n|\n/).map(x => x.trim()).filter(Boolean);
/** At most `max` letters in a piece, cut after a sentence, else after a word. */
export function sayParts(ps: string[], max = 900): string[] {
  const out: string[] = [];
  for (const p of ps) { let s = p.trim(); while (s.length > max) { const h = s.slice(0, max), k = Math.max(h.lastIndexOf('. '), h.lastIndexOf('? '), h.lastIndexOf('! '), h.lastIndexOf('। ')), cut = k > max / 3 ? k + 1 : h.lastIndexOf(' ') > 0 ? h.lastIndexOf(' ') : max; out.push(s.slice(0, cut).trim()); s = s.slice(cut).trim(); } if (s) out.push(s); }
  return out;
}
const SCRIPT: [RegExp, string][] = [[/[஀-௿]/g, 'ta-IN'], [/[ऀ-ॿ]/g, 'hi-IN'], [/[ఀ-౿]/g, 'te-IN'], [/[ಀ-೿]/g, 'kn-IN'], [/[ഀ-ൿ]/g, 'ml-IN'], [/[ঀ-৿]/g, 'bn-IN'], [/[઀-૿]/g, 'gu-IN'], [/[਀-੿]/g, 'pa-IN'], [/[଀-୿]/g, 'or-IN']];
/** By its letters: Hindi letters may be Marathi, so the person's own language is kept when it is one that uses them. */
export function onPage(t: string, mine: string): string {
  const n = (t.match(/\p{L}/gu) ?? []).length; if (!n) return 'en-IN'; const hit = SCRIPT.find(([r]) => (t.match(r) ?? []).length * 2 > n); if (!hit) return 'en-IN';
  return hit[1] === 'hi-IN' && /^(mr|ne|kok|sa)/.test(mine) ? `${mine.split('-')[0]}-IN` : hit[1];
}
