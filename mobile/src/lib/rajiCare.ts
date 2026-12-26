import D from './rajiCareList';
// Somebody writes about hurting themselves, or about being raped, stalked or beaten: the care answer with 14416 and 112 comes first, also without internet,
// with a used-up day, or when the small model on this phone would answer. The list and the words are the server's own (backend/app/raji_care.py; tests/test_raji_care.py compares the two files).
export type Care = 'care' | 'maybe' | null;
export type CareLine = { how: 'care' | 'maybe'; lang: string; text: string; actions: { label: string; url: string }[] };

const NOT_WORDS = /[\u0000-\u002f\u003a-\u0040\u005b-\u0060\u007b-\u00a9\u00ab-\u00b4\u00b6-\u00b9\u00bb-\u00bf\u00d7\u00f7\u0964\u0965\u0970\u060c\u061b\u061f\u06d4\u2000-\u206f\u20a0-\u20cf\u2100-\u2bff\u3000-\u303f\ud800-\udfff\ufeff]+/g;
export function plain(text: string): string {
  const t = (text ?? '').normalize('NFKC').toLowerCase().replace(/['’‘`\u200b-\u200d\ufeff\u093c]/g, '').replace(/\u0901/g, '\u0902').replace(NOT_WORDS, ' ').replace(/(.)\1{2,}/g, '$1');
  return ` ${t.trim().split(/\s+/).join(' ')} `;
}
let made: { harmless: RegExp; sure: RegExp; maybe: RegExp; old: RegExp } | null = null;
function rules() {
  if (made) return made;
  const words = Object.entries(D.words).reverse();
  const rx = (list: string[], flags = '') => new RegExp(words.reduce((s, [a, b]) => s.split(`<${a}>`).join(`(?:${b})`), list.map(p => `(?:${p})`).join('|')), flags);
  return (made = { harmless: rx(D.harmless, 'g'), sure: rx(D.sure), maybe: rx(D.maybe), old: new RegExp(D.old, 'i') });
}
export function careLevel(text: string): Care {
  if (!text) return null;
  const r = rules(), t = plain(text).slice(0, 4100), s = t.replace(r.harmless, ' # ');
  if (r.sure.test(s) || r.old.test(s === t ? text : s)) return 'care';
  return r.maybe.test(s) ? 'maybe' : null;
}
const LETTERS: [RegExp, string][] = [[/[\u0900-\u097f]/, 'hi'], [/[\u0b80-\u0bff]/, 'ta'], [/[\u0c00-\u0c7f]/, 'te'], [/[\u0c80-\u0cff]/, 'kn'], [/[\u0d00-\u0d7f]/, 'ml'], [/[\u0980-\u09ff]/, 'bn'], [/[\u0a80-\u0aff]/, 'gu'], [/[\u0a00-\u0a7f]/, 'pa'], [/[\u0b00-\u0b7f]/, 'or'], [/[\u0600-\u06ff]/, 'ur']];
const HINDI = /\b(mujhe|mujhko|mera|meri|main|mai|hai|hain|hoon|nahi|nahin|raha|rahi|karna|kar|ko|se|ho|gaya)\b/gi;
/** The language of the words themselves; English letters: Hindi when two of its small words are there, else the app's own language, else English. */
export function careLang(text: string, app?: string | null): string {
  const say = D.say as Record<string, string>; const hit = LETTERS.find(([r]) => r.test(text));
  if (hit) return hit[1] === 'hi' && app === 'mr' ? 'mr' : hit[1] === 'bn' && app === 'as' ? 'as' : hit[1];
  if ((text.match(HINDI) ?? []).length >= 2) return 'hi-Latn';
  return app && say[app] ? app : 'en';
}
export function careLine(text: string, app?: string | null): CareLine | null {
  const how = careLevel(text); if (!how) return null;
  const lang = careLang(text, app), call = (D.call as Record<string, string>)[lang] ?? D.call.en;
  return { how, lang, text: (D.say as Record<string, string>)[lang], actions: ['14416', '112'].map(n => ({ label: call.replace('{n}', n), url: `tel:${n}` })) };
}
