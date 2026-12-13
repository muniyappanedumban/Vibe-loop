/** Emoji keyboard search, in English and Hindi (Devanagari, and Hindi written in English letters).
 *  A drawn emoji is found by its own name, its mood, and the everyday words for that mood. Pure: test/mojiText.test.ts. */
const MOOD: Record<string, string> = {
  // VibeMoji
  Joy: 'happy smile glad joy khush khushi muskaan hasi खुश ख़ुशी मुस्कान हँसी',
  Love: 'love heart crush pyaar pyar dil mohabbat प्यार दिल मोहब्बत इश्क़',
  Chill: 'chill cool relax mast thanda मस्त ठंडा आराम',
  Wow: 'wow surprise shock amazing waah wah hairaan वाह हैरान अद्भुत',
  Feels: 'sad cry feelings miss dukh udaas rona दुख उदास रोना भावुक',
  Fierce: 'angry mad fierce gussa naraz गुस्सा नाराज़ नाराज',
  Silly: 'silly funny lol laugh joke mazak masti मज़ाक मज़ाकिया मस्ती',
  Hype: 'hype excited fire star josh joshila जोश उत्साह',
  Calm: 'calm peace sukoon shanti शांति सुकून शांत',
  Party: 'party celebrate birthday festival jashn tyohar पार्टी जश्न त्योहार जन्मदिन',
  // BubbleMoji
  Chatty: 'chat talk gossip baat gapshap बात गपशप बातचीत',
  Cheer: 'cheer happy yay khush shabash खुश शाबाश',
  Curious: 'curious think question hmm soch sawaal सोच सवाल जिज्ञासु',
  Cozy: 'cozy hug warm comfy jhappi gale झप्पी गले आराम',
  Cheeky: 'cheeky wink tease naughty natkhat shararat नटखट शरारत',
};
/** Hindi section names for the keyboard tabs (English stays the key). */
export const MOOD_HI: Record<string, string> = {
  Joy: 'खुशी', Love: 'प्यार', Chill: 'मस्त', Wow: 'वाह', Feels: 'भावना', Fierce: 'गुस्सा', Silly: 'मस्ती', Hype: 'जोश', Calm: 'शांति', Party: 'जश्न',
  Chatty: 'बातें', Cheer: 'शाबाश', Curious: 'सोच', Cozy: 'आराम', Cheeky: 'शरारत',
};
export const fold = (s: string) => s.normalize('NFC').toLowerCase().replace(/[​-‍ँ़]/g, '').trim();
const words = Object.fromEntries(Object.entries(MOOD).map(([k, v]) => [k, fold(`${k} ${v} ${MOOD_HI[k] ?? ''}`)]));

export const moodWords = (category: string): string => words[category] ?? '';
/** Every word typed must be found (name, mood, mood words); an empty search finds everything. */
export function mojiMatches(m: { name: string; category: string; words?: string }, q: string): boolean {
  const ts = fold(q).split(/\s+/).filter(Boolean); if (!ts.length) return true;
  const hay = fold(m.name) + ' ' + (m.words ? fold(m.words) : words[m.category] ?? fold(m.category));
  return ts.every(t => hay.split(' ').some(w => w.startsWith(t)) || (t.length > 2 && hay.includes(t)));
}
