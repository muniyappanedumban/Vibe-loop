/** LoopVib for Enterprise, the "rji" section of the company panel: what to show for each answer of GET /ent/rji and POST /ent/rji/ask
 *  (backend/app/rji_support.py, vibeloop10). No model writes these answers: they are the company's own figures and the Enterprise help pages. */

export type EntRjiInfo = { on: boolean; helpPages: number; topics: string[]; automated: boolean; note: string };
export type EntRjiSource = { slug: string; title: string };
export type EntRjiAnswer = { kind: 'data' | 'help' | 'refused' | 'none'; answer: string | null; topic?: string; source?: EntRjiSource; sources?: EntRjiSource[]; contact?: boolean; say?: string; automated: true };

/** Questions the server answers from the company's own figures; only the topics this person's role may see are offered. */
export const TOPIC_ASKS: Record<string, string> = {
  branches: 'How many branches do we have?', brands: 'How many brands do we have?', people: 'How many people and seats do we have?',
  limits: 'What are our limits?', status: 'What is our company status?', role: 'What is my role?',
};
export const starters = (topics: string[]): string[] => topics.map(t => TOPIC_ASKS[t]).filter((x): x is string => !!x);

/** The section exists only when the panel lists it (every switch on, and this person's role allows it). */
export const rjiShown = (sections: string[] | null | undefined): boolean => !!sections?.includes('rji');

/** A typed question the server will take (2 to 500 characters), or what is wrong with it. */
export function questionProblem(q: string): string | null {
  const t = q.trim(); return t.length < 2 ? 'Write a question first.' : t.length > 500 ? 'Keep the question under 500 characters.' : null;
}

/** The words shown for a reply, and where they came from. Every reply is marked as automated. */
export function shownAnswer(a: EntRjiAnswer): { text: string; from: string; sources: EntRjiSource[] } {
  const sources = (a.sources ?? []).filter(s => s && typeof s.title === 'string' && typeof s.slug === 'string');
  const text = a.answer ?? a.say ?? 'There is no answer for this yet.';
  const from = a.kind === 'data' ? "From your company's own figures" : a.kind === 'help' ? 'From the Enterprise help pages' : a.kind === 'refused' ? 'Not shown for your role' : 'No help page on this yet';
  return { text, from, sources };
}

/** What the section says about where answers come from. With no help pages on, it says so instead of promising them. */
export const sourceLine = (info: EntRjiInfo): string =>
  info.helpPages > 0 ? `Answers come from your company's own figures and the ${info.helpPages} Enterprise help pages. No AI model writes them.`
    : "Answers come from your company's own figures. The Enterprise help pages are not turned on, so how-to questions have no answer yet. No AI model writes them.";
