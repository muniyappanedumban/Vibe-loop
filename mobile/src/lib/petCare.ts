// Pets, part 1 (server switches petMood, petHealth, petFood, rajiPets; all OFF). The server decides; these are only its words and small counts.
export type Mood = 'happy' | 'playful' | 'calm' | 'love' | 'sleepy' | 'sad' | 'angry' | 'afraid' | 'hungry' | 'unwell';
export const MOODS: Mood[] = ['happy', 'playful', 'calm', 'love', 'sleepy', 'sad', 'angry', 'afraid', 'hungry', 'unwell'];
export type Parts = { mood: boolean; health: boolean; food: boolean; raji: boolean };
export type Kept = { mood: Mood; at: number };
export type Care = { id: string; name: string; species: string; parts: Parts; moods: Kept[]; clues: Record<string, string[]>; signs: { id: string; name: string }[] };
export type Guess = { mood: Mood | null; agree: number; of: number };
export type Food = { name: string; verdict: 'fine' | 'little' | 'never'; say: string };
export const cap = (s: string) => s.slice(0, 1).toUpperCase() + s.slice(1);
/** short_high -> Short high */
export const words = (id: string) => cap(id.replace(/_/g, ' '));
export const guessLine = (g: Guess, name: string) => (g.mood ? `${name} may be ${g.mood}. ${g.agree} of ${g.of} clues agree.` : g.of < 2 ? 'Not sure from one clue. Add another.' : 'Not sure. The clues do not agree.');
/** The feelings kept in the last 7 days, most often first. Nothing kept = nothing shown. */
export function week(moods: Kept[], now: number): [Mood, number][] { const n = new Map<Mood, number>(); for (const m of moods) if (m.at > now - 7 * 86_400_000 && m.at <= now) n.set(m.mood, (n.get(m.mood) ?? 0) + 1); return [...n].sort((a, b) => b[1] - a[1]); }
export const tabsOf = (p: Parts) => (['mood', 'health', 'food'] as const).filter(k => p[k]);
