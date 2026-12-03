// Tanglish typing help (audit O7): Roman letters → Tamil for the word being typed. Our own rules plus a word list, on the phone: nothing is sent anywhere.
// Only suggests: the person taps the chip or ignores it. Switch: features.tanglishTyping === true (OFF by default). Pure (test/tanglish.test.ts).
import { isRomanWord } from './hinglish';

/** Common spoken words where the letter rules guess wrong (ந/ன/ண, ல/ள, long vowels typed short, doubled letters typed once). */
export const WORDS: Record<string, string> = {
  vanakkam: 'வணக்கம்', nandri: 'நன்றி', naan: 'நான்', nan: 'நான்', nee: 'நீ', ni: 'நீ', neenga: 'நீங்க', avan: 'அவன்', aval: 'அவள்', avanga: 'அவங்க', naanga: 'நாங்க',
  enna: 'என்ன', epdi: 'எப்படி', eppadi: 'எப்படி', enga: 'எங்க', yaar: 'யார்', yaaru: 'யாரு', eppo: 'எப்போ', yen: 'ஏன்', en: 'என்', un: 'உன்',
  illa: 'இல்ல', illai: 'இல்லை', iruku: 'இருக்கு', irukku: 'இருக்கு', iruka: 'இருக்கா', irukka: 'இருக்கா', aama: 'ஆமா', ama: 'ஆமா', sari: 'சரி', seri: 'சரி',
  sapadu: 'சாப்பாடு', saapadu: 'சாப்பாடு', saptiya: 'சாப்பிட்டியா', thanni: 'தண்ணி', veedu: 'வீடு', veetla: 'வீட்டுல', velai: 'வேலை', vela: 'வேலை',
  amma: 'அம்மா', appa: 'அப்பா', anna: 'அண்ணா', akka: 'அக்கா', thambi: 'தம்பி', thangachi: 'தங்கச்சி', machan: 'மச்சான்', macha: 'மச்சா', da: 'டா', di: 'டி',
  romba: 'ரொம்ப', nalla: 'நல்ல', konjam: 'கொஞ்சம்', naal: 'நாள்', naalu: 'நாலு', vaa: 'வா', va: 'வா', vanga: 'வாங்க', vaanga: 'வாங்க', po: 'போ', poi: 'போய்', ponga: 'போங்க', inga: 'இங்க', anga: 'அங்க',
  ippo: 'இப்போ', innaiku: 'இன்னைக்கு', naalaiku: 'நாளைக்கு', nalaiku: 'நாளைக்கு', nethu: 'நேத்து', seekiram: 'சீக்கிரம்',
  enaku: 'எனக்கு', enakku: 'எனக்கு', unaku: 'உனக்கு', unakku: 'உனக்கு', theriyum: 'தெரியும்', theriyathu: 'தெரியாது', puriyuthu: 'புரியுது',
  oru: 'ஒரு', rendu: 'ரெண்டு', moonu: 'மூணு', tamil: 'தமிழ்', tamizh: 'தமிழ்', kadhal: 'காதல்', pongal: 'பொங்கல்', dosai: 'தோசை', idli: 'இட்லி',
};
const VOWELS: [string, string, string][] = [   // roman, on its own, after a consonant. Longest first.
  ['aa', 'ஆ', 'ா'], ['ai', 'ஐ', 'ை'], ['au', 'ஔ', 'ௌ'], ['ee', 'ஈ', 'ீ'], ['ii', 'ஈ', 'ீ'], ['oo', 'ஊ', 'ூ'], ['uu', 'ஊ', 'ூ'],
  ['a', 'அ', ''], ['e', 'எ', 'ெ'], ['i', 'இ', 'ி'], ['o', 'ஒ', 'ொ'], ['u', 'உ', 'ு'],
];
const CONS: [string, string][] = [   // longest first; a pair such as "nd" keeps the vowel for its last letter
  ['thth', 'த்த'], ['nth', 'ந்த'], ['ndh', 'ந்த'], ['tth', 'த்த'], ['cch', 'ச்ச'], ['ngk', 'ங்க'], ['ngg', 'ங்க'], ['ng', 'ங்க'], ['nj', 'ஞ்ச'], ['nd', 'ண்ட'], ['mb', 'ம்ப'], ['rr', 'ற்ற'], ['tr', 'ற்ற'],
  ['zh', 'ழ'], ['th', 'த'], ['dh', 'த'], ['ch', 'ச'], ['sh', 'ஷ'], ['bh', 'ப'], ['ph', 'ப'], ['kh', 'க'], ['gh', 'க'],
  ['k', 'க'], ['g', 'க'], ['c', 'க'], ['q', 'க'], ['t', 'ட'], ['d', 'ட'], ['p', 'ப'], ['b', 'ப'], ['m', 'ம'], ['y', 'ய'], ['r', 'ர'], ['l', 'ல'],
  ['v', 'வ'], ['w', 'வ'], ['s', 'ச'], ['j', 'ஜ'], ['h', 'ஹ'], ['f', 'ஃப'], ['z', 'ழ'], ['x', 'க்ஸ'],
];
const PULLI = '்';

/** One Roman word → Tamil. A consonant without a vowel gets its dot, also at the end: "paal" → பால். "n" is ந at the start and ன elsewhere. */
export function byRules(word: string): string {
  const w = word.toLowerCase(); let out = '', i = 0, open = false;   // open = the last letter is a consonant still waiting for its vowel
  while (i < w.length) {
    const end = w.slice(i);
    const c = end === 'ng' ? ['ng', 'ங'] as const : !i && end.startsWith('tr') ? ['tr', 'ட்ர'] as const : !open && i && /^ch[aeiou]/.test(end) ? ['ch', 'ச்ச'] as const   // meeting, train, pachai
      : CONS.find(x => w.startsWith(x[0], i)) ?? (w[i] === 'n' ? ['n', i ? 'ன' : 'ந'] as const : undefined);
    if (c) { out += (open ? PULLI : '') + c[1]; i += c[0].length; open = true; continue; }
    const v = VOWELS.find(x => w.startsWith(x[0], i)); if (!v) return '';
    out += open ? v[2] : v[1]; i += v[0].length; open = false;
  }
  return out + (open ? PULLI : '');
}

/** The suggestion for the word being typed (the last one), or null. */
export function suggest(text: string): { from: string; to: string } | null {
  const m = /([A-Za-z]+)$/.exec(text); if (!m || !isRomanWord(m[1])) return null;
  const k = m[1].toLowerCase(), to = (Object.prototype.hasOwnProperty.call(WORDS, k) ? WORDS[k] : '') || byRules(k);
  return to ? { from: m[1], to } : null;
}
