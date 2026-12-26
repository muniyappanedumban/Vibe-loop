// Which of our own poster letters (textFonts.ts) go with a festival's letters. Latin words only: every Indian script keeps letters that carry it.
const POSTER: Record<string, string> = { jakarta: 'elegant', outfit: 'hand', manrope: 'poster', sora: 'retro' };
export const latin = (s: string) => /^[\u0020-\u017F\u2010-\u2026]+$/.test(s);
export const posterFont = (type: string | undefined, words: string, may?: { id: string }[]): string | undefined => { const f = POSTER[type ?? '']; return f && latin(words.trim()) && may?.some(x => x.id === f) ? f : undefined; };
