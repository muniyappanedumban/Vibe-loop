/** Top categories of the search, the staff side (backend/app/search_categories.py). Pure; test/searchCats.test.ts. */
export type Part = 'popular' | 'trending' | 'searched' | 'rating' | 'fresh';
export type CatRow = { id: string; where: string; name: string; of?: string | null; n: number; week: number; before: number; sold: number; rated: number; stars: number | null; searched: number; searchedBefore: number; parts: Record<Part, number>; score: number; first: boolean; off: boolean; extra: string[] };
export type CatRule = { v: number; weights: Record<Part, number>; least: number; off: string[]; first: string[]; words: Record<string, string[]> };
export type CatTest = { fits: { id: string; name: string; in: string; of?: string | null; n: number; inside?: number; why: string }[]; related: { id: string; name: string; in: string }[] };
export const SAY: [Part, string, string][] = [['popular', 'Much there', 'Things live now and things sold'], ['trending', 'Growing', 'New things and searches this week against last week'], ['searched', 'Searched for', 'People who searched its words this week'], ['rating', 'Well rated', 'Average stars'], ['fresh', 'New things', 'How much came this week']];
export const FIRST_MOST = 12;
/** First on or off. What is put first is not hidden any more. */
export const withFirst = (r: CatRule, id: string): CatRule => (r.first.includes(id) ? { ...r, first: r.first.filter(x => x !== id) } : r.first.length >= FIRST_MOST ? r : { ...r, first: [...r.first, id], off: r.off.filter(x => x !== id) });
/** Hidden or not. What is hidden is not first any more. */
export const withOff = (r: CatRule, id: string): CatRule => (r.off.includes(id) ? { ...r, off: r.off.filter(x => x !== id) } : { ...r, off: [...r.off, id], first: r.first.filter(x => x !== id) });
export const moved = (r: CatRule, id: string, by: -1 | 1): CatRule => { const l = [...r.first], i = l.indexOf(id), j = i + by; if (i < 0 || j < 0 || j >= l.length) return r; [l[i], l[j]] = [l[j], l[i]]; return { ...r, first: l }; };
export const withWords = (r: CatRule, id: string, text: string): CatRule => { const w = text.split(',').map(x => x.trim()).filter(Boolean), { [id]: _was, ...rest } = r.words; return { ...r, words: w.length ? { ...rest, [id]: w } : rest }; };
/** The score with the numbers on the page, so staff see the new order before they save. The server counts the same way. */
export const scoreOf = (c: CatRow, w: Record<Part, number>): number => Math.round(SAY.reduce((n, [p]) => n + (w[p] ?? 0) * c.parts[p], 0) / (SAY.reduce((n, [p]) => n + (w[p] ?? 0), 0) || 1));
export function inOrder(rows: CatRow[], r: CatRule): (CatRow & { now: number })[] {
  const at = (id: string) => { const i = r.first.indexOf(id); return i < 0 ? r.first.length : i; };
  return rows.map(c => ({ ...c, now: scoreOf(c, r.weights) })).sort((a, b) => at(a.id) - at(b.id) || b.now - a.now || b.n - a.n || a.name.localeCompare(b.name));
}
export const finds = (c: CatRow, q: string, where: string): boolean => (!where || c.where === where) && q.trim().toLowerCase().split(/\s+/).every(w => `${c.name} ${c.of ?? ''} ${c.extra.join(' ')}`.toLowerCase().includes(w));
/** What stops saving, in words; '' when nothing does. */
export const wrong = (r: CatRule): string => SAY.some(([p]) => !Number.isInteger(r.weights[p]) || r.weights[p] < 0 || r.weights[p] > 10) ? 'Each number is 0 to 10.' : !SAY.some(([p]) => r.weights[p] > 0) ? 'At least one number must be more than 0.' : !Number.isInteger(r.least) || r.least < 0 || r.least > 1000 ? 'Things needed: 0 to 1,000.' : '';
