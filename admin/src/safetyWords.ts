// R127 word lists (backend/app/safety_words.py). One entry per line. Pure; test/safetyWords.test.ts.
export type Words = { lists: Record<string, string[]>; allow: string[]; categories: string[]; on: boolean };
export const ALLOW = 'allow';
/** The lines of a box as the server keeps them: one space between words, lower case, no empty lines, no repeats. */
export const lines = (text: string) => [...new Set(text.split('\n').map(l => l.trim().replace(/\s+/g, ' ').toLowerCase()).filter(Boolean))];
/** Only the boxes that really changed are sent, so another admin's change to a different list is kept. */
export function changes(w: Words, draft: Record<string, string>): { lists: Record<string, string[]>; allow?: string[] } | null {
  const out: { lists: Record<string, string[]>; allow?: string[] } = { lists: {} }; let any = false;
  for (const [k, text] of Object.entries(draft)) {
    const now = k === ALLOW ? w.allow : w.lists[k] ?? []; const next = lines(text);
    if (next.join('\n') === now.join('\n')) continue;
    any = true; if (k === ALLOW) out.allow = next; else out.lists[k] = next;
  }
  return any ? out : null;
}
