/** What the emoji keyboard offers while somebody writes (owner 13 Dec; features.emojiSuggest): our drawn emojis and icons for the last words typed, in English,
 *  Hindi and Hindi in English letters. Worked out on the phone; nothing typed is sent anywhere. Pure: test/mojiSuggest.test.ts. */
import { fold, moodWords } from './mojiSearch';
import { MOODS_BY_PLAIN } from './mojiText';
import { fromKey } from './mojiKeyRules';
export type Offer = { key: string; pack: 'vibe' | 'bubble' | 'icon'; id: number; name: string; category: string; words?: string };
/** Everyday chat words besides the ones the search knows. */
export const KEYWORDS: Record<string, string[]> = {
  Joy: ['happy', 'yay', 'nice', 'good', 'great', 'smile', 'mast', 'super'], Love: ['love', 'heart', 'cute', 'miss', 'crush', 'luv'], Silly: ['lol', 'haha', 'lmao', 'funny', 'joke', 'dead'],
  Wow: ['wow', 'omg', 'whoa', 'shock', 'what', 'really'], Feels: ['sad', 'cry', 'sorry', 'miss', 'tired', 'ugh'], Fierce: ['angry', 'mad', 'grr', 'fight', 'beast'],
  Hype: ['fire', 'lit', 'hype', 'win', 'goat', 'slay', 'lets', 'go'], Calm: ['calm', 'chill', 'relax', 'sleep', 'peace', 'zen'], Party: ['party', 'bday', 'birthday', 'celebrate', 'congrats', 'cheers'], Chill: ['chill', 'vibe', 'cool', 'ok'],
  Chatty: ['hi', 'hey', 'hello', 'sup', 'yo', 'talk'], Cheer: ['congrats', 'yay', 'proud', 'win'], Curious: ['what', 'why', 'how', 'hmm', '?'], Cozy: ['tea', 'chai', 'home', 'cozy', 'night'], Cheeky: ['lol', 'wink', 'tease', 'hehe'],
};
const MORE: Record<string, string> = {
  Chatty: 'namaste namaskar hii helo kaise suno नमस्ते नमस्कार हाय हैलो', Cheer: 'thanks thank thankyou shukriya dhanyavaad badhai धन्यवाद शुक्रिया बधाई', Joy: 'accha acha badhiya morning अच्छा बढ़िया', Feels: 'maaf alvida माफ़ सॉरी अलविदा',
  Cozy: 'goodnight coffee ghar चाय कॉफी घर रात', Curious: 'kya kyun kaise kab क्या क्यों कैसे कब', Hype: 'chalo चलो', Chill: 'okay theek weekend ठीक', Party: 'diwali holi eid christmas दिवाली होली ईद', Fierce: 'bakwas बकवास',
};
const split = (s: string) => fold(s).split(/[^\p{L}\p{M}\p{N}?]+/u).flatMap(w => (w.length > 1 && w.endsWith('?') ? [w.replace(/\?+$/, ''), '?'] : [w])).filter(Boolean);
const WORDS: Record<string, string[]> = Object.fromEntries(Object.keys(KEYWORDS).map(c => [c, [...new Set([...split(moodWords(c)), ...KEYWORDS[c], ...split(MORE[c] ?? '')])]]));
/** The words staff added (GET /app-config emojiKeyboard.words): {"chai": ["b12", "i5"]}. Anything unreadable is left out. */
export function adminWords(v: unknown): [string, string[]][] {
  if (!v || typeof v !== 'object' || Array.isArray(v)) return [];
  return Object.entries(v).slice(0, 300).map(([w, ks]) => [split(w)[0] ?? '', (Array.isArray(ks) ? ks : []).filter(k => fromKey(k)).slice(0, 8)] as [string, string[]]).filter(([w, ks]) => w && ks.length);
}
export function suggestMoji(text: string, all: Offer[], o: { admin?: [string, string[]][]; mine?: string[]; n?: number } = {}): Offer[] {
  const n = o.n ?? 14, tail = text.slice(-120), typing = /[\p{L}\p{M}\p{N}]$/u.test(tail), ts = split(tail).slice(-4); const at = (ws: readonly string[]) => {      // which of the typed words it fits: the newest counts most
    for (let i = ts.length - 1; i >= 0; i--) if (ws.some(w => w === ts[i] || (typing && i === ts.length - 1 && ts[i].length > 2 && w.startsWith(ts[i])))) return i; return -1; };
  const moods = Object.keys(WORDS).map(c => [c, at(WORDS[c])] as const).filter(x => x[1] >= 0).sort((a, b) => b[1] - a[1]).map(x => x[0]);
  for (const ch of [...tail].reverse().slice(0, 12)) { const m = MOODS_BY_PLAIN[ch]; if (m) { for (const c of m) if (!moods.includes(c)) moods.push(c); break; } }      // a normal emoji was typed: ours of the same mood
  if (!ts.length && !moods.length) return [];
  const by = new Map(all.map(m => [m.key, m])), out = new Map<string, Offer>(); const add = (m: Offer | undefined) => { if (m && out.size < n) out.set(m.key, m); };
  for (const [w, ks] of o.admin ?? []) if (at([w]) >= 0) ks.forEach(k => add(by.get(k)));
  all.filter(m => m.words).map(m => [m, at(split(m.words!))] as const).filter(x => x[1] >= 0).sort((a, b) => b[1] - a[1]).slice(0, 4).forEach(x => add(x[0]));
  (o.mine ?? []).map(k => by.get(k)).filter(m => m && moods.includes(m.category)).slice(0, 4).forEach(add);
  const rows = moods.flatMap(c => (['vibe', 'bubble'] as const).map(p => all.filter(m => m.pack === p && m.category === c))).filter(r => r.length);
  for (let i = 0; out.size < n && rows.some(r => i < r.length); i++) rows.forEach(r => add(r[i]));
  const long = ts.filter(t => t.length > 3); if (long.length) all.filter(m => !m.words && fold(m.name).split(' ').some(w => long.includes(w))).slice(0, 4).forEach(add);
  return [...out.values()];
}
/** A space before it when it follows a word, so "Hi" and an emoji don't stick together. */
export const spaced = (text: string, cursor: number | undefined, add: string): string => (/[\p{L}\p{M}\p{N}.,!?]$/u.test(text.slice(0, cursor ?? text.length)) ? ' ' : '') + add;
