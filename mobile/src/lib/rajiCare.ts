import D from './rajiCareList';
// Somebody writes about hurting themselves, or about being raped, stalked or beaten: the care answer with 14416 and 112 comes first, also without internet,
// with a used-up day, or when the small model on this phone would answer. The list and the words are the server's own (backend/app/raji_care.py; tests/test_raji_care.py compares the two files).
export type Care = 'care' | 'maybe' | null;
export type CareLine = { how: 'care' | 'maybe'; lang: string; text: string; /** 112 first when it has already happened */ numbers: string[]; actions: { label: string; url: string }[] };

const NOT_WORDS = /[\u0000-\u002f\u003a-\u0040\u005b-\u0060\u007b-\u00a9\u00ab-\u00b4\u00b6-\u00b9\u00bb-\u00bf\u00d7\u00f7\u0964\u0965\u0970\u060c\u061b\u061f\u06d4\u2000-\u206f\u20a0-\u20cf\u2100-\u2bff\u3000-\u303f\ud800-\udfff\ufeff]+/g;
export function plain(text: string): string {
  const t = (text ?? '').normalize('NFKC').toLowerCase().replace(/['’‘`\u200b-\u200d\ufeff\u093c]/g, '').replace(/\u0901/g, '\u0902').replace(NOT_WORDS, ' ').replace(/(.)\1{2,}/g, '$1');
  return ` ${t.trim().split(/\s+/).join(' ')} `;
}
type Rules = Record<'harmless' | 'sure' | 'maybe' | 'event' | 'story' | 'made' | 'own' | 'while' | 'study' | 'done' | 'soft' | 'past' | 'still' | 'old', RegExp> & { same: Map<string, string>; both: RegExp[][] };
let ready: Rules | null = null;
function rules(): Rules {
  if (ready) return ready;
  const words = Object.entries(D.words).reverse();
  const rx = (list: string[], flags = '') => new RegExp(words.reduce((s, [a, b]) => s.split(`<${a}>`).join(`(?:${b})`), list.map(p => `(?:${p})`).join('|')), flags);
  return (ready = { harmless: rx(D.harmless, 'g'), study: rx(D.study, 'g'), sure: rx(D.sure), maybe: rx(D.maybe), event: rx(D.event), story: rx(D.story), made: rx(D.made), own: rx(D.own), while: rx(D.while), done: rx(D.done), soft: rx(D.soft, 'g'), past: rx(D.past), still: rx(D.still), old: new RegExp(D.old, 'i'),
    same: new Map(D.same.flatMap(([a, b]) => a.split('|').map(w => [w, b] as [string, string]))), both: D.both.map(p => p.map(x => new RegExp(x))) });
}
/** One letter more, less, other, or two letters the wrong way round. */
function near(a: string, b: string): boolean {
  if (a === b) return true;
  if (Math.abs(a.length - b.length) > 1) return false;
  let i = 0; while (i < Math.min(a.length, b.length) && a[i] === b[i]) i++;
  return a.slice(i + 1) === b.slice(i + 1) || a.slice(i + 1) === b.slice(i) || a.slice(i) === b.slice(i + 1)
    || (a.length === b.length && a[i] === b[i + 1] && a[i + 1] === b[i] && a.slice(i + 2) === b.slice(i + 2));
}
function usual(t: string): string {
  const { same } = rules();
  return ` ${t.trim().split(' ').map(w => same.get(w) ?? (w.length > 6 && w[0] >= 'a' && w[0] <= 'z' ? D.near.find(n => n[0] === w[0] && near(w, n)) ?? w : w)).join(' ')} `;
}
function look(t: string, text: string): Care {
  const r = rules(); let s = t.replace(r.harmless, ' # '); const told = !r.while.test(s), asWritten = s === t;
  if (told && r.made.test(s) && !r.own.test(s)) return null;
  s = s.replace(r.study, ' # ');
  if (r.sure.test(s) || r.old.test(asWritten && s === t ? text : s)) return 'care';
  const story = told && r.story.test(s);
  if (r.done.test(s) && !story) return 'care';
  if (r.event.test(s) && !story) return 'maybe';
  return r.maybe.test(s) || (!story && r.both.some(([a, b]) => a.test(s) && b.test(s))) ? 'maybe' : null;
}
/** As it was written, and once more with the usual spelling: the stronger of the two. The server has a second look on top (raji_care.second_look), which can only add. */
export function careLevel(text: string): Care {
  if (!text) return null;
  const t = plain(text).slice(0, 4100), how = look(t, text), u = how === 'care' ? t : usual(t);
  return u === t ? how : look(u, u) ?? how;
}
/** It has already happened, or a life is at risk this minute: 112 first (raji_care.urgent). */
function now(t: string, text: string): boolean {
  const r = rules(); let s = t.replace(r.harmless, ' # '); const told = !r.while.test(s);
  if (told && ((r.made.test(s) && !r.own.test(s)) || r.story.test(s))) return false;
  s = s.replace(r.study, ' # ');
  if (r.past.test(s) && !r.still.test(s)) return false;
  if (r.sure.test(s) || r.old.test(text)) s = s.replace(r.soft, ' # ');
  return r.done.test(s) || r.event.test(s);
}
export function careUrgent(text: string): boolean {
  if (!careLevel(text)) return false;
  const t = plain(text).slice(0, 4100), u = usual(t);
  return now(t, text) || (u !== t && now(u, u));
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
function told(key: 'urgent' | 'care', lang: string, read?: Record<string, string>): string {
  const all = (key === 'urgent' ? D.urgent : D.say) as Record<string, string>, id = `${lang}|${key}`, mark = (D.marks as Record<string, string>)[id];
  return lang === 'en' || (!!mark && read?.[id] === mark) ? all[lang] : `${key === 'urgent' ? '112' : '14416'}\n${all[lang]}\n\n${all.en}`;
}
/** `read`: the marks of the translations a named native reader said yes to (the app's config, careRead). Without it, or with other words than this app carries, the translation stands between the number and the English line, as on the server (raji_care.told). */
export function careLine(text: string, app?: string | null, read?: Record<string, string>): CareLine | null {
  const how = careLevel(text); if (!how) return null;
  const lang = careLang(text, app), call = (D.call as Record<string, string>)[lang] ?? D.call.en, urgent = careUrgent(text), numbers = urgent ? ['112', '14416'] : ['14416', '112'];
  return { how, lang, text: told(urgent ? 'urgent' : 'care', lang, read), numbers, actions: numbers.map(n => ({ label: call.replace('{n}', n), url: `tel:${n}` })) };
}
