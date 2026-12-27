/** Two big halves are drawn only for a plain question with two answers: no picture on an answer, no right answer (a quiz says that in its rows). */
export type Side = { text: string; votes?: number; pic?: string | null };
export const twoSided = (p: { options: Side[]; quiz?: unknown } | null | undefined): boolean => !!p && p.options.length === 2 && !p.quiz && p.options.every(o => !o.pic);
/** How the row is shared, in whole percent that add up to 100. Before the person voted, and without a vote: half and half. */
export function halves(a: number, b: number): [number, number] { const t = a + b; if (!(t > 0)) return [50, 50]; const x = Math.round((a / t) * 100); return [x, 100 - x]; }
/** The narrow side keeps room for its words. */
export const widths = ([a, b]: [number, number]): [number, number] => { const x = Math.min(70, Math.max(30, a)); return b === 100 - a ? [x, 100 - x] : [50, 50]; };
