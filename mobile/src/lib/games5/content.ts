// Our own question sets (R51) — written for VibeLoop, no outside content. Kept small and plain; admins can add more later.
export const THIS_OR_THAT: [string, string][] = [['Filter coffee', 'Masala chai'], ['Beach', 'Hills'], ['Idli', 'Paratha'], ['Train journey', 'Road trip'], ['Rain', 'Winter'],
  ['Cricket', 'Football'], ['Early bird', 'Night owl'], ['Movies at home', 'Movies in a hall'], ['Biryani', 'Pizza'], ['Text', 'Call']];
export const EMOJI: { clue: string; answer: string; alt?: string[] }[] = [
  { clue: '🌧️☂️🚶', answer: 'rain walk', alt: ['walk in the rain'] }, { clue: '🍛🔥🌶️', answer: 'spicy curry' }, { clue: '🏏🏆🇮🇳', answer: 'cricket cup' },
  { clue: '🚂⛰️☕', answer: 'hill train' }, { clue: '🪁☀️🌾', answer: 'kite festival' }, { clue: '🪔✨🍬', answer: 'festival of lights', alt: ['deepavali', 'diwali'] },
  { clue: '🎓📚✏️', answer: 'exam time', alt: ['exams'] }, { clue: '🌊🏖️🐚', answer: 'beach day' }];
export const RIDDLES: { lang: 'en' | 'ta' | 'hi'; q: string; a: string; alt?: string[] }[] = [
  { lang: 'en', q: 'I have keys but open no locks. What am I?', a: 'keyboard', alt: ['piano'] },
  { lang: 'en', q: 'The more you take, the more you leave behind. What are they?', a: 'footsteps', alt: ['steps'] },
  { lang: 'en', q: 'What has hands but cannot clap?', a: 'clock' },
  { lang: 'hi', q: 'एक थाल मोतियों से भरा, सबके सिर पर औंधा धरा। (What is it?)', a: 'आकाश', alt: ['sky', 'aakash'] },
  { lang: 'ta', q: 'காலையில் நான்கு கால், மதியம் இரண்டு கால், மாலையில் மூன்று கால் — யார்? (Who?)', a: 'மனிதன்', alt: ['human', 'manithan', 'man'] },
];
export const DUEL: { q: string; a: string[]; ok: number }[] = [
  { q: 'Capital of Tamil Nadu?', a: ['Madurai', 'Chennai', 'Coimbatore'], ok: 1 }, { q: '12 × 12 = ?', a: ['124', '144', '132'], ok: 1 },
  { q: 'National bird of India?', a: ['Peacock', 'Parrot', 'Eagle'], ok: 0 }, { q: 'Which is a prime number?', a: ['21', '27', '29'], ok: 2 },
  { q: 'How many days in a leap year?', a: ['365', '366', '364'], ok: 1 }, { q: 'Which river is called Dakshin Ganga?', a: ['Godavari', 'Krishna', 'Kaveri'], ok: 0 },
  { q: 'Fastest land animal?', a: ['Cheetah', 'Horse', 'Tiger'], ok: 0 }, { q: '1 km = ? m', a: ['100', '1000', '10000'], ok: 1 },
  { q: 'Which is not a vowel?', a: ['A', 'E', 'K'], ok: 2 }, { q: 'Sun rises in the…', a: ['West', 'East', 'North'], ok: 1 }];
/** Answers compare loosely: case, spaces and punctuation don't matter; listed alternatives count. */
export const norm = (s: string) => s.toLowerCase().normalize('NFC').replace(/[^\p{L}\p{N}]+/gu, '');
export const isRight = (given: string, a: string, alt: string[] = []) => !!norm(given) && [a, ...alt].some(x => norm(x) === norm(given));
/** Quiz Duel score: right answers score 10 + up to 10 for speed (10 s limit). */
export const duelPoints = (right: boolean, ms: number) => (right ? 10 + Math.max(0, Math.floor(10 - Math.min(10000, Math.max(0, ms)) / 1000)) : 0);
