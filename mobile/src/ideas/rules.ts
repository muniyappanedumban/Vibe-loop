// Rules of the new features without a phone or a network, so they can be tested (test/ideas26.test.ts).

// ---- the printable story book ----
const esc = (x: string) => x.replace(/[&<>"]/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]!));
export const bookHtml = (who: string, pages: { q: string; text: string; day: string }[]): string =>
  `<html><head><meta charset="utf-8"><style>body{font-family:Georgia,serif;padding:32px;color:#0E1838}h1{font-size:34px}section{page-break-inside:avoid;margin:0 0 36px}h2{font-size:20px}p{font-size:16px;line-height:1.6;white-space:pre-wrap}small{color:#545B72}</style></head><body>${who ? `<h1>${esc(who)}</h1>` : ''}${pages.map(p => `<section><h2>${esc(p.q)}</h2><p>${esc(p.text)}</p><small>${esc(p.day)}</small></section>`).join('')}</body></html>`;

// ---- voice mode ----
export type Order = { do: 'call' | 'message' | 'search' | 'post' | 'read' | 'stop' | 'none'; who?: string; text?: string };
const norm = (s: string) => s.normalize('NFC').replace(/[.?!,।]+/g, ' ').replace(/\s+/g, ' ').trim();
// The word that says what to do, in the six languages and in English letters. Tamil, Telugu, Kannada, Malayalam and Hindi put it at the end, English at the start.
const CALL = /^(?:please )?(?:call|phone|ring)\s+(.+)$|^(.+?)\s*(?:க்கு|வுக்கு|கு|ku|ko|को|కి|కు|ki|ಗೆ|ge|ന്|ക്ക്)\s*(?:போன் பண்ணு|போன் போடு|கால் பண்ணு|phone pannu|phone podu|call pannu|call karo|phone karo|फोन करो|फ़ोन करो|कॉल करो|फोन लगाओ|ఫోన్ చెయ్యి|కాల్ చెయ్యి|call chey|phone chey|ಫೋನ್ ಮಾಡು|ಕಾಲ್ ಮಾಡು|call maadu|phone maadu|വിളിക്കൂ|വിളിക്ക്|ഫോൺ ചെയ്യൂ|vilikku)$/i;
const MSG = /^(?:please )?(?:message|text|tell|send (?:a )?message to)\s+(\S+(?: \S+)?)\s+(?:that|saying|:)\s+(.+)$|^(?:please )?(?:message|text|tell)\s+(\S+)\s+(.+)$|^(\S+?)\s*(?:க்கு|வுக்கு|ku|ko|को|కి|కు|ki|ಗೆ|ge|ക്ക്|ന്)\s+(?:மெசேஜ்|message|मैसेज|మెసేజ్|ಮೆಸೇಜ್|മെസേജ്)\s*[:\-]?\s*(.+)$/i;
const SEARCH = /^(?:search(?: for)?|find|look for)\s+(.+)$|^(.+?)\s+(?:தேடு|thedu|खोजो|ढूंढो|dhoondo|వెతుకు|vethuku|ಹುಡುಕು|huduku|തിരയൂ|തിരയുക)$/i;
const POST = /^(?:post|share)\s+(?:that |this )?(.+)$|^(.+?)\s+(?:போஸ்ட் பண்ணு|post pannu|पोस्ट करो|post karo|పోస్ట్ చెయ్యి|ಪೋಸ್ಟ್ ಮಾಡು|പോസ്റ്റ് ചെയ്യൂ)$/i;
const READ = /^(?:read|what'?s new|read (?:it|aloud|my messages|messages)|படி|வாசி|padi|पढ़ो|पढो|padho|చదువు|chaduvu|ಓದು|odu|വായിക്കൂ)$/i;
const STOP = /^(?:stop|cancel|no|enough|நிறுத்து|வேண்டாம்|vendam|niruthu|रुको|नहीं|बंद करो|nahi|ruko|ఆపు|వద్దు|vaddu|ನಿಲ್ಲಿಸು|ಬೇಡ|beda|നിർത്തൂ|വേണ്ട|venda)$/i;
const YES = /^(?:yes|yeah|ok|okay|do it|send|ஆமா|ஆமாம்|சரி|aama|sari|हाँ|हां|जी|ठीक है|haan|ha|theek hai|అవును|సరే|avunu|sare|ಹೌದು|ಸರಿ|haudu|അതെ|ശരി|athe|shari)$/i;
const got = (m: RegExpMatchArray | null) => m?.slice(1).filter(x => x !== undefined).map(x => x.trim()) ?? null;

export function orderOf(said: string): Order {
  const t = norm(said); if (!t) return { do: 'none' };
  if (STOP.test(t)) return { do: 'stop' }; if (READ.test(t)) return { do: 'read' }; let g = got(t.match(CALL)); if (g) return { do: 'call', who: g[0] };
  g = got(t.match(MSG)); if (g?.[1]) return { do: 'message', who: g[0], text: g[1] }; g = got(t.match(SEARCH)); if (g) return { do: 'search', text: g[0] }; g = got(t.match(POST)); if (g) return { do: 'post', text: g[0] };
  return { do: 'none' };
}
export const saidYes = (t: string) => YES.test(norm(t)); export const saidNo = (t: string) => STOP.test(norm(t));
const NUMS: string[][] = [['1', 'one', 'first', 'ஒன்று', 'ஒண்ணு', 'onnu', 'एक', 'ek', 'ఒకటి', 'okati', 'ಒಂದು', 'ondu', 'ഒന്ന്'], ['2', 'two', 'second', 'இரண்டு', 'ரெண்டு', 'rendu', 'दो', 'do', 'రెండు', 'ಎರಡು', 'eradu', 'രണ്ട്', 'randu'], ['3', 'three', 'third', 'மூன்று', 'மூணு', 'moonu', 'तीन', 'teen', 'మూడు', 'moodu', 'ಮೂರು', 'mooru', 'മൂന്ന്', 'moonnu']];
/** "Say 1 or 2": which one (0, 1, 2), or -1. A name works too when only one of them has it. */
export function pickOf(said: string, names: string[]): number {
  const t = norm(said).toLowerCase(); const n = NUMS.findIndex(w => w.includes(t)); if (n >= 0) return n < names.length ? n : -1;
  const hit = names.map((x, i) => (x.toLowerCase() === t ? i : -1)).filter(i => i >= 0); return hit.length === 1 ? hit[0] : -1;
}
/** Friends that fit a spoken name: the whole name first, then a name that begins with it. At most three. */
export function fits<X extends { name: string; handle?: string }>(who: string, list: X[]): X[] {
  const q = norm(who).toLowerCase(); if (!q) return []; const same = list.filter(f => f.name.toLowerCase() === q || f.handle?.toLowerCase().replace('@', '') === q); if (same.length) return same.slice(0, 3);
  return list.filter(f => f.name.toLowerCase().split(' ').some(w => w.startsWith(q) || (q.length > 3 && q.startsWith(w) && w.length > 3))).slice(0, 3);
}

// ---- an order to RAJI in a group ----
export const planLine = (t: string): boolean => /^\s*@raji\b[\s,:]*(?:please\s+)?(?:plan|make a plan)\b\s*\S/i.test(t);
