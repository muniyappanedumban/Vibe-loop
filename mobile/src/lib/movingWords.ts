// Moving captions (captionStyles, OFF): which word of a caption is being said. A caption has only its start and end, so a longer word gets more of the time. Pure (test/clipParts.test.ts).
export const MOVING = ['word', 'karaoke', 'type', 'bounce'] as const; export type Moving = (typeof MOVING)[number];
export const isMoving = (s: string): s is Moving => (MOVING as readonly string[]).includes(s);
export const wordsOf = (text: string) => text.trim().split(/\s+/).filter(Boolean);
/** u: 0 to 1 of the caption's time. The words are done a little before the end, so that the last one can be read. */
export function wordAt(words: string[], u: number): { i: number; f: number } {
  const need = words.map(w => [...w].length + 2), all = need.reduce((a, b) => a + b, 0); let left = Math.max(0, Math.min(1, u / 0.9)) * all;
  for (let i = 0; i < need.length; i++) { if (left < need[i]) return { i, f: left / need[i] }; left -= need[i]; }
  return { i: Math.max(0, words.length - 1), f: 1 };
}
/** Three words at a time: the row of word i. */
export const rowOf = (words: string[], i: number, k = 3) => { const g = Math.floor(i / k) * k; return words.slice(g, g + k).map((w, j) => ({ w, n: g + j })); };
/** Typed so far; the whole text at 0.9 of the time. */
export const typedAt = (text: string, u: number) => { const l = [...text]; return l.slice(0, Math.ceil(Math.max(0, Math.min(1, u / 0.9)) * l.length)).join(''); };
/** When a caption is over: its own end, else the next caption, else as long as it takes to say. */
export function endOf(c: { text: string; at: number; until?: number }, all: { at: number }[]): number {
  const next = all.filter(x => x.at > c.at).sort((a, b) => a.at - b.at)[0]?.at; const say = c.at + Math.max(1.5, wordsOf(c.text).length * 0.42 + 0.4);
  return typeof c.until === 'number' ? c.until : next !== undefined ? Math.min(next, say) : say;
}
