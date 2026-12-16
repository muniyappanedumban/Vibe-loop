// A store's logo, drawn on the phone from its own name: no pictures of others, no model.
export const LOGO_SHAPES = ['round', 'awning', 'arch', 'ring'] as const;
export type LogoShape = (typeof LOGO_SHAPES)[number];
/** Ground and letters; every pair is readable (7:1 or more, test/storeRules.test.ts). */
export const LOGO_COLOURS: [string, string][] = [['#1E2A78', '#FFFFFF'], ['#7A1F2B', '#FFF3E0'], ['#0B4F3A', '#FFFFFF'], ['#FFC857', '#2B1B00'], ['#4A1E6B', '#FFFFFF'], ['#FFE3D3', '#5A1A0A'], ['#10223B', '#FFD27A'], ['#DDF3E4', '#0B3D2A']];
/** The first letters of the first two words that carry the name ("The", "Sri" and "of" don't). Whole letters, also in Tamil or Hindi. */
export function initials(name: string): string {
  const skip = new Set(['the', 'sri', 'shri', 'new', 'of', 'and', '&']); const w = name.trim().split(/\s+/).filter(Boolean); const real = w.filter(x => !skip.has(x.toLowerCase())); const use = (real.length ? real : w).slice(0, 2);
  const first = (x: string) => { const S = (Intl as any).Segmenter; return S ? [...new S(undefined, { granularity: 'grapheme' }).segment(x)][0]?.segment ?? '' : /^[^\p{M}]\p{M}*/u.exec(x)?.[0] ?? x[0]; };
  return use.map(x => first(x).toUpperCase()).join('') || 'S';
}
