// "Know it" (features.knowIt): from what the camera page says about the last looks to one name, and to how sure it is. The files know 960 birds, 2100 plants, 1020 insects and 1000 everyday things of the whole world; for some
// well-known ones of India the names people really use stand here. Pure, tested in test/know.test.ts.
export const KINDS = ['things', 'birds', 'plants', 'insects'] as const; export type Kind = typeof KINDS[number];
export type Look = [string, number][];
export type Known = { name: string; latin: string; sure: number };
const NONE = /^(background|none|__background__)$/i;

/** "Pavo cristatus (Indian Peafowl)" → the everyday name and the name science uses. */
export function split(label: string): { name: string; latin: string } {
  const m = label.match(/^(.*?)\s*\(([^)]*)\)\s*$/), one = (s: string) => { const x = s.split(',')[0]!.replace(/_/g, ' ').trim(); return x.charAt(0).toUpperCase() + x.slice(1); };
  return m ? { name: one(m[2]!) || m[1]!, latin: m[1]! } : /^[A-Z][a-z]+ [a-z-]+( [a-z-]+)?$/.test(label) ? { name: label, latin: label } : { name: one(label), latin: '' };
}
/** The last looks together: what most of them see. One look alone never makes a name. */
export function together(looks: Look[], least = 3): { list: Known[]; state: 'looking' | 'sure' | 'maybe' | 'none' } {
  const l = looks.slice(-4); if (l.length < least) return { list: [], state: 'looking' }; const sum = new Map<string, number>(); for (const x of l) for (const [n, s] of x) if (!NONE.test(n.trim())) sum.set(n, (sum.get(n) ?? 0) + s);
  const list = [...sum].map(([n, s]) => ({ ...split(n), sure: Math.round((s / l.length) * 100) / 100 })).sort((a, b) => b.sure - a.sure).slice(0, 3), top = list[0]?.sure ?? 0;
  return top >= 0.6 ? { list, state: 'sure' } : top >= 0.25 ? { list: list.filter(x => x.sure >= 0.08), state: 'maybe' } : { list: [], state: 'none' };
}

const L = ['hi', 'ta', 'te', 'kn', 'ml', 'bn', 'mr', 'gu'];
const OWN: Record<string, string[]> = {
  'Pavo cristatus': ['मोर', 'மயில்', 'నెమలి', 'ನವಿಲು', 'മയിൽ', 'ময়ূর', 'मोर', 'મોર'], 'Corvus splendens': ['कौआ', 'காகம்', 'కాకి', 'ಕಾಗೆ', 'കാക്ക', 'কাক', 'कावळा', 'કાગડો'], 'Psittacula krameri': ['तोता', 'கிளி', 'చిలుక', 'ಗಿಳಿ', 'തത്ത', 'টিয়া', 'पोपट', 'પોપટ'],
  'Columba livia': ['कबूतर', 'புறா', 'పావురం', 'ಪಾರಿವಾಳ', 'പ്രാവ്', 'পায়রা', 'कबूतर', 'કબૂતર'], 'Passer domesticus': ['गौरैया', 'சிட்டுக்குருவி', 'పిచ్చుక', 'ಗುಬ್ಬಚ್ಚಿ', 'അങ്ങാടിക്കുരുവി', 'চড়ুই', 'चिमणी', 'ચકલી'],
  'Mangifera indica': ['आम', 'மா', 'మామిడి', 'ಮಾವು', 'മാവ്', 'আম', 'आंबा', 'આંબો'], 'Cocos nucifera': ['नारियल', 'தென்னை', 'కొబ్బరి', 'ತೆಂಗು', 'തെങ്ങ്', 'নারকেল', 'नारळ', 'નાળિયેર'], 'Hibiscus rosa-sinensis': ['गुड़हल', 'செம்பருத்தி', 'మందారం', 'ದಾಸವಾಳ', 'ചെമ്പരത്തി', 'জবা', 'जास्वंद', 'જાસૂદ'],
  'Helianthus annuus': ['सूरजमुखी', 'சூரியகாந்தி', 'పొద్దుతిరుగుడు', 'ಸೂರ್ಯಕಾಂತಿ', 'സൂര്യകാന്തി', 'সূর্যমুখী', 'सूर्यफूल', 'સૂર્યમુખી'], 'Punica granatum': ['अनार', 'மாதுளை', 'దానిమ్మ', 'ದಾಳಿಂಬೆ', 'മാതളം', 'ডালিম', 'डाळिंब', 'દાડમ'],
  'Carica papaya': ['पपीता', 'பப்பாளி', 'బొప్పాయి', 'ಪಪ್ಪಾಯಿ', 'പപ്പായ', 'পেঁপে', 'पपई', 'પપૈયું'], 'Psidium guajava': ['अमरूद', 'கொய்யா', 'జామ', 'ಸೀಬೆ', 'പേര', 'পেয়ারা', 'पेरू', 'જામફળ'], 'Zea mays': ['मक्का', 'மக்காச்சோளம்', 'మొక్కజొన్న', 'ಮೆಕ್ಕೆಜೋಳ', 'ചോളം', 'ভুট্টা', 'मका', 'મકાઈ'],
  'Mimosa pudica': ['छुई-मुई', 'தொட்டாற்சிணுங்கி', 'అత్తిపత్తి', 'ನಾಚಿಕೆ ಮುಳ್ಳು', 'തൊട്ടാവാടി', 'লজ্জাবতী', 'लाजाळू', 'લજામણી'], 'Apis mellifera': ['मधुमक्खी', 'தேனீ', 'తేనెటీగ', 'ಜೇನುನೊಣ', 'തേനീച്ച', 'মৌমাছি', 'मधमाशी', 'મધમાખી'] };
/** The name people use in this language, or nothing: then the English one stands alone. */
export const ownName = (latin: string, lang: string): string | null => OWN[latin]?.[L.indexOf(lang.split('-')[0]!)] ?? null;

export type Find = { k: Kind; name: string; latin: string; at: number };
/** A find once, the newest first. */
export const add = (l: Find[], f: Find, most: number): Find[] => [f, ...l.filter(x => !(x.k === f.k && x.name === f.name))].slice(0, most);
export const readFinds = (r: any): Find[] => (Array.isArray(r) ? r : []).filter((x: any) => KINDS.includes(x?.k) && typeof x.name === 'string' && typeof x.latin === 'string' && typeof x.at === 'number').map((x: any) => ({ k: x.k, name: x.name.slice(0, 80), latin: x.latin.slice(0, 80), at: x.at }));
