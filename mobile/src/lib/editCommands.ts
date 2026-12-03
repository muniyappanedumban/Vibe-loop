// R49 §11 chat-based editing WITHOUT AI: plain rules turn a typed command (English, Tamil, Hindi words) into timeline edits.
// Unknown commands are said back as "not understood" — nothing is guessed. Pure (tested).
import { type Hist, onTrack, add, remove, resize, asOne, endAt, endLocked, type Track } from './timeline';
export type Cmd = { kind: 'captionSize'; size: 'bigger' | 'smaller' } | { kind: 'trimTo'; seconds: number } | { kind: 'removeTrack'; track: Track } | { kind: 'addTitle'; text: string } | { kind: 'cutPart'; from: number; to: number } | { kind: 'pauses' } | { kind: 'unknown' };
const RX: [RegExp, (m: RegExpMatchArray) => Cmd][] = [
  [/\b(bigger|larger|big)\b.*\bcaption|caption.*\b(bigger|larger)\b|பெரிய.*(எழுத்து|caption)|बड़ा.*(कैप्शन|caption)/i, () => ({ kind: 'captionSize', size: 'bigger' })],
  [/\b(smaller|small)\b.*\bcaption|caption.*\bsmaller\b/i, () => ({ kind: 'captionSize', size: 'smaller' })],
  [/\b(\d{1,3})\s*(?:-|\s)?(?:sec|second|seconds|s)\b.*\b(version|cut|video)\b|make it (\d{1,3})\s*s/i, m => ({ kind: 'trimTo', seconds: Number(m[1] ?? m[3]) })],
  [/\bremove\b.*\b(music|sound effects?|sfx|b-?roll|overlays?)\b/i, m => ({ kind: 'removeTrack', track: (({ music: 'music', 'sound effect': 'sfx', 'sound effects': 'sfx', sfx: 'sfx', broll: 'broll', 'b-roll': 'broll', overlay: 'overlay', overlays: 'overlay' } as Record<string, Track>)[m[1].toLowerCase()] ?? 'sfx') })],
  [/\b(?:add|put)\b.*\btitle\b[:\s]+["“]?(.{1,60}?)["”]?$/i, m => ({ kind: 'addTitle', text: m[1].trim() })],
];
export const parse = (text: string): Cmd => { for (const [rx, f] of RX) { const m = text.trim().match(rx); if (m) return f(m); } return indian(text); };

// India first: the same edits in Indian languages, in their own script or typed in English letters, also mixed ("music ah remove pannu", "caption bada karo").
// Whole words only; a word must name WHAT and another word what to DO, or it stays "not understood". Not yet read by native speakers.
const DO = {
  remove: 'remove delete hatao hata hatado nikalo nikaal nikal hatva eduthudu neeku theesey teesey thiseyyi tegi tegedu kalayu kadho kadhi sorao kadh हटाओ हटा हटाएं हटाएँ निकालो निकाल काढा काढून নীকাল সরাও সরান বাদ હટાવો કાઢો ਹਟਾਓ ਕੱਢੋ நீக்கு நீக்கவும் எடுத்துடு తీసేయి తొలగించు తీసేయండి ತೆಗೆ ತೆಗೆದುಹಾಕಿ ഒഴിവാക്കുക കളയുക',
  bigger: 'bigger larger bada badi bade perusu periya perusa pedda peddaga dodda doddadu valuthu valiya boro motha motu vadda बड़ा बड़ी बड़े मोठे मोठा मोठी বড় বড় મોટા મોટું મોટી ਵੱਡਾ ਵੱਡੇ ਵੱਡੀ பெரிய பெரிசு பெரிதாக்கு பெருசு పెద్ద పెద్దగా పెద్దది ದೊಡ್ಡ ದೊಡ್ಡದು ದೊಡ್ಡದಾಗಿ വലുത് വലിയ വലുതാക്കുക',
  smaller: 'smaller chota choti chote chinna chinnadhu sinna chikka cheriya cheruthu chhoto lahan nanu छोटा छोटी छोटे लहान ছোট નાના નાનું નાની ਛੋਟਾ ਛੋਟੇ ਛੋਟੀ சின்ன சிறிய சிறிதாக்கு சின்னதா చిన్న చిన్నగా చిన్నది ಚಿಕ್ಕ ಚಿಕ್ಕದು ಚಿಕ್ಕದಾಗಿ ചെറുത് ചെറിയ ചെറുതാക്കുക',
};
const WHAT = {
  captions: 'caption captions subtitle subtitles कैप्शन कॅप्शन सबटाइटल ক্যাপশন সাবটাইটেল કૅપ્શન કેપ્શન ਕੈਪਸ਼ਨ கேப்ஷன் வசனம் எழுத்து క్యాప్షన్ క్యాప్షన్లు ಕ್ಯಾಪ್ಷನ್ ക്യാപ്ഷൻ',
  music: 'music song gaana gana paattu paatu pattu paata haadu sangeet isai म्यूजिक म्यूज़िक संगीत गाना गाणे মিউজিক গান সঙ্গীত મ્યુઝિક સંગીત ગીત ਸੰਗੀਤ ਗਾਣਾ இசை பாட்டு மியூசிக் మ్యూజిక్ సంగీతం పాట ಸಂಗೀತ ಮ್ಯೂಸಿಕ್ ಹಾಡು സംഗീതം പാട്ട് മ്യൂസിക്',
  pauses: 'pause pauses silence silent gap gaps khamoshi chuppi mounam nishabdam खामोशी ख़ामोशी चुप्पी शांतता নীরবতা મૌન ਚੁੱਪ மௌனம் அமைதி இடைவெளி నిశ్శబ్దం మౌనం ನಿಶ್ಶಬ್ದ ಮೌನ നിശബ്ദത മൗനം',
};
const setOf = (o: Record<string, string>) => Object.entries(o).map(([k, v]) => [k, new Set(v.split(' '))] as const);
const DOS = setOf(DO), WHATS = setOf(WHAT);
const SECS = /^(s|sec|secs|second|seconds|सेकंड|सेकेंड|सेकण्ड|সেকেন্ড|સેકન્ડ|ਸਕਿੰਟ|வினாடி|விநாடி|செகண்ட்|సెకన్లు|సెకను|సెకండ్లు|ಸೆಕೆಂಡು|ಸೆಕೆಂಡ್|സെക്കൻഡ്|സെക്കന്റ്)$/;
const SHORTEN = new Set('video version cut karo kar do banao bana pannu pannunga aakku cheyyi chey maadu maadi cheyyu koro karo kara वीडियो व्हिडिओ करो बनाओ करा ভিডিও করো বানাও વિડિઓ વીડિયો કરો બનાવો ਵੀਡੀਓ ਕਰੋ ਬਣਾਓ வீடியோ பண்ணு ஆக்கு మార్చు వీడియో చేయి ವೀಡಿಯೊ ಮಾಡಿ ಮಾಡು വീഡിയോ ആക്കുക ചെയ്യുക'.split(' '));
/** ௩௦, ३०, ৩০ … → 30: the ten digits of every Indian script stand in order. */
const digits = (t: string) => t.replace(/[०-९০-৯੦-੯૦-૯୦-୯௦-௯౦-౯೦-೯൦-൯]/g, c => String((c.charCodeAt(0) - 0x966) % 0x80));
function indian(text: string): Cmd {
  const t = digits(text.normalize('NFC').toLowerCase()), w = t.replace(/(\d)([^\d\s.:])/g, '$1 $2').split(/[^\p{L}\p{M}\p{N}.]+/u).filter(Boolean);
  const range = t.match(/(\d{1,4}(?:\.\d)?)\s*(?:s|sec|secs|seconds?)?\s*(?:-|–|to|se|till|until|से|முதல்|నుండి|ರಿಂದ|മുതൽ|থেকে|થી|ਤੋਂ)\s*(\d{1,4}(?:\.\d)?)/u);
  // Indian scripts join endings to the noun (இசை → இசையை, సంగీతం → సంగీతాన్ని): the start of the word is enough there, for WHAT only
  const starts = (s: Set<string>, x: string) => !/^[a-z]/.test(x) && [...s].some(k => k.length >= 3 && !/^[a-z]/.test(k) && x.startsWith(k));
  const has = (l: ReturnType<typeof setOf>) => l.find(([, s]) => w.some(x => s.has(x) || (l === WHATS && starts(s, x))))?.[0];
  const act = has(DOS), what = has(WHATS);
  if (range && (act === 'remove' || w.includes('cut')) && !what && Number(range[2]) > Number(range[1])) return { kind: 'cutPart', from: Number(range[1]), to: Number(range[2]) };
  if (what === 'pauses' && (act === 'remove' || w.includes('cut'))) return { kind: 'pauses' };
  if (what === 'captions' && (act === 'bigger' || act === 'smaller')) return { kind: 'captionSize', size: act };
  if ((what === 'captions' || what === 'music') && act === 'remove') return { kind: 'removeTrack', track: what };
  const n = w.findIndex(x => SECS.test(x));
  if (n > 0 && /^\d{1,3}$/.test(w[n - 1]) && !range && !what && !act && w.some(x => SHORTEN.has(x))) return { kind: 'trimTo', seconds: Number(w[n - 1]) };
  return { kind: 'unknown' };
}
/** Apply only what was asked; everything else stays. Returns the new history and a sentence for the person. */
export function apply(h: Hist, c: Cmd): { h: Hist; said: string } {
  switch (c.kind) {
    case 'captionSize': { let n = h; for (const e of onTrack(h.now, 'captions')) { const sz = Number((e.data?.size as number) ?? 28); n = { ...n, now: { ...n.now, els: n.now.els.map(x => (x.id === e.id && !x.locked ? { ...x, data: { ...x.data, size: Math.max(12, Math.min(96, sz + (c.size === 'bigger' ? 6 : -6))) } } : x)) } }; }
      return { h: n === h ? h : { past: [...h.past, h.now].slice(-50), now: n.now, future: [] }, said: `Captions made ${c.size}.` }; }
    case 'trimTo': { if (h.now.posted && c.seconds >= 1) { if (endLocked(h)) return { h, said: 'The end of the video is locked. Unlock it first.' }; const n = endAt(h, c.seconds); return { h: n, said: n === h ? `The video is already ${Math.round(h.now.duration)} s.` : c.seconds >= h.now.duration ? 'The whole video is back.' : `Cut to ${c.seconds} seconds. Undo brings it back.` }; }
      if (c.seconds < 1 || c.seconds >= h.now.duration) return { h, said: `The video is already ${Math.round(h.now.duration)} s.` }; let n = h;
      for (const e of h.now.els.filter(x => !x.deleted)) { if (e.start >= c.seconds) n = remove(n, e.id); else if (e.end > c.seconds) n = resize(n, e.id, 'end', c.seconds); }
      return { h: asOne(h, { ...n.now, duration: c.seconds }), said: `Cut to ${c.seconds} seconds. Undo brings it back.` }; }
    case 'removeTrack': { let n = h; for (const e of onTrack(h.now, c.track)) n = remove(n, e.id); return { h: n, said: n === h ? 'Nothing there to remove.' : 'Removed — Undo brings it back.' }; }
    case 'addTitle': return { h: add(h, { track: 'motion', start: 0, end: Math.min(3, h.now.duration), label: c.text, data: { kind: 'title' } }), said: `Title “${c.text}” added at the start.` };
    case 'cutPart': { const to = Math.min(c.to, h.now.duration); if (c.from >= to) return { h, said: `The video is only ${Math.round(h.now.duration)} s.` };
      return { h: add(h, { track: 'video', start: c.from, end: to, label: 'Cut', data: { cut: true } }), said: `${c.from}–${to} s cut out. Undo brings it back.` }; }
    case 'pauses': return { h, said: 'Pauses can be found after the video is posted: open its timeline from Edit post.' };
    default: return { h, said: 'Not understood yet. Try: “bigger captions”, “make a 30 second version”, “remove music”, “add title: Namma Ooru”.' };
  }
}
