// R71 #71 Hinglish typing help: Roman letters → Hindi (Devanagari) for the word being typed. Our own rules plus a word list,
// on the phone: nothing is sent anywhere, no model download. It only SUGGESTS: the person taps the chip to swap the word,
// or ignores it. Switch: features.hinglishTyping === true (OFF by default). No react-native imports (test/hinglish.test.ts).

/** Common words where the letter rules guess wrong (schwa, nasal, long vowels written short). Admin can add more later via config. */
export const WORDS: Record<string, string> = {
  namaste: 'नमस्ते', kya: 'क्या', hai: 'है', hain: 'हैं', ho: 'हो', main: 'मैं', mein: 'में', me: 'में', hum: 'हम', tum: 'तुम', aap: 'आप',
  nahi: 'नहीं', nahin: 'नहीं', haan: 'हाँ', ha: 'हाँ', kaise: 'कैसे', kaisa: 'कैसा', kaun: 'कौन', kab: 'कब', kahan: 'कहाँ', kyun: 'क्यों', kyu: 'क्यों',
  accha: 'अच्छा', acha: 'अच्छा', theek: 'ठीक', thik: 'ठीक', bhai: 'भाई', dost: 'दोस्त', ghar: 'घर', khana: 'खाना', pani: 'पानी', paani: 'पानी',
  dhanyavad: 'धन्यवाद', shukriya: 'शुक्रिया', pyaar: 'प्यार', pyar: 'प्यार', dil: 'दिल', aaj: 'आज', kal: 'कल', abhi: 'अभी', phir: 'फिर',
  bahut: 'बहुत', bohot: 'बहुत', sab: 'सब', ek: 'एक', do: 'दो', teen: 'तीन', yeh: 'यह', ye: 'ये', woh: 'वह', wo: 'वो', aur: 'और', ya: 'या',
  ka: 'का', ki: 'की', ke: 'के', ko: 'को', se: 'से', par: 'पर', tak: 'तक', bhi: 'भी', toh: 'तो', to: 'तो', na: 'ना', ji: 'जी',
};

// Longest match first. Independent vowel forms (word start / after a vowel) and matras (after a consonant).
const VOWELS: [string, string, string][] = [   // roman, independent, matra
  ['aa', 'आ', 'ा'], ['ai', 'ऐ', 'ै'], ['au', 'औ', 'ौ'], ['ee', 'ई', 'ी'], ['ii', 'ई', 'ी'], ['oo', 'ऊ', 'ू'], ['uu', 'ऊ', 'ू'],
  ['a', 'अ', ''], ['e', 'ए', 'े'], ['i', 'इ', 'ि'], ['o', 'ओ', 'ो'], ['u', 'उ', 'ु'],
];
const CONS: [string, string][] = [
  ['ksh', 'क्ष'], ['chh', 'छ'], ['shr', 'श्र'], ['gy', 'ज्ञ'],
  ['kh', 'ख'], ['gh', 'घ'], ['ch', 'च'], ['jh', 'झ'], ['th', 'थ'], ['dh', 'ध'], ['ph', 'फ'], ['bh', 'भ'], ['sh', 'श'],
  ['k', 'क'], ['g', 'ग'], ['c', 'क'], ['j', 'ज'], ['t', 'त'], ['d', 'द'], ['n', 'न'], ['p', 'प'], ['f', 'फ़'], ['b', 'ब'], ['m', 'म'],
  ['y', 'य'], ['r', 'र'], ['l', 'ल'], ['v', 'व'], ['w', 'व'], ['s', 'स'], ['h', 'ह'], ['z', 'ज़'], ['q', 'क'], ['x', 'क्स'],
];
const VIRAMA = '्';
const at = <T extends [string, ...string[]]>(list: T[], w: string, i: number): T | undefined => list.find(e => w.startsWith(e[0], i));

/** One Roman word → Devanagari by the letter rules. A final consonant drops its "a" (Hindi schwa): "dil" → दिल, not दिला. */
export function byRules(word: string): string {
  const w = word.toLowerCase(); let out = ''; let i = 0; let afterCons = false;
  while (i < w.length) {
    const c = at(CONS, w, i);
    if (c) {
      if (afterCons) out += VIRAMA;          // two consonants in a row join: "dost" → दोस्त
      out += c[1]; i += c[0].length; afterCons = true; continue;
    }
    const v = at(VOWELS, w, i);
    if (v) { out += afterCons ? v[2] : v[1]; i += v[0].length; afterCons = false; continue; }
    out += w[i]; i += 1; afterCons = false;  // anything else stays as typed
  }
  return out;
}

/** Only plain a–z words of 2–20 letters are offered: names, links, numbers and English-looking text are left alone by the caller's choice. */
/** Everyday English words: spelling them in an Indian script letter by letter gives nonsense (Saturday), so nothing is offered. A word that is also Hindi (to, do, me, main, the) is not in here. */
export const ENGLISH = new Set(('monday tuesday wednesday thursday friday saturday sunday january february march april june july august september october november december today tomorrow yesterday morning afternoon evening night week weekend month year time'
  + ' minute hour day hello hey bye thanks thank please sorry welcome congrats congratulations happy birthday good great nice best better bad yes no not okay ok and but or if'
  + ' then because with without from for of on in at by about after before this that these those there here where when what why who how which is are was'
  + ' were be been have has had will would can could should must may might did does done you your yours we our they them their he she his her him'
  + ' it its my mine come coming go going get got give take make made see look watch call message send sent phone video photo picture meeting office work working home'
  + ' school college class exam book food lunch dinner breakfast tea coffee water love like miss know think want need feel tell ask talk speak wait stop start open close help'
  + ' free busy late early ready new old big small more less much many very really just also only again always never now later soon friend friends family mother father brother'
  + ' sister baby people everyone someone something anything nothing everything money price buy sell order shop ticket train bus flight car road house room party movie music song game play win'
  + ' online offline link app group chat post story').split(' '));
export const isRomanWord = (w: string) => /^[a-z]{2,20}$/i.test(w) && !ENGLISH.has(w.toLowerCase());

/** The suggestion for the word being typed (the last one), or null. */
export function suggest(text: string, extra: Record<string, string> = {}): { from: string; to: string } | null {
  const m = /([A-Za-z]+)$/.exec(text); if (!m || !isRomanWord(m[1])) return null;
  const k = m[1].toLowerCase(); const to = extra[k] ?? WORDS[k] ?? byRules(k);
  return to && to !== m[1] ? { from: m[1], to } : null;
}

/** Swap the last word for its suggestion (keeps everything before it). */
export const apply = (text: string, s: { from: string; to: string }) => (text.endsWith(s.from) ? text.slice(0, text.length - s.from.length) + s.to : text);
