// The studio desk's own sums (pages/StudioDesk.tsx). Pure; test/studioDesk.test.ts.
export type FilmRow = { on?: boolean; maxQuality?: string; perDay?: number; maxMin?: number; atOnce?: number; parts?: Record<string, boolean> };
export type StudioLayer = Record<string, unknown> & { studioTools?: Record<string, Record<string, unknown>> };
export const WHERE: [string, string][] = [['base', 'Everyone'], ['mode:glow', 'Glow'], ['mode:hush', 'Hush'], ['acct:general', 'General accounts'], ['acct:professional', 'Professional accounts'], ['acct:organisation', 'Organisations']];
export const film = (l: StudioLayer | undefined): FilmRow => (l?.studioTools?.project ?? {}) as FilmRow;
/** One value of the film editor in one layer; undefined takes it out again. null: nothing is left in the layer. The other values and tools stay. */
export function withFilm(l: StudioLayer | undefined, v: Partial<FilmRow>): StudioLayer | null {
  const row: Record<string, unknown> = { ...film(l), ...v }; for (const k of Object.keys(row)) if (row[k] === undefined || (k === 'parts' && !Object.keys(row[k] as object).length)) delete row[k];
  const { project: _p, ...tools } = l?.studioTools ?? {}; const all = Object.keys(row).length ? { ...tools, project: row } : tools; const { studioTools: _s, ...rest } = l ?? {};
  const out: StudioLayer = Object.keys(all).length ? { ...rest, studioTools: all } : rest; return Object.keys(out).length ? out : null;
}
export const withPart = (l: StudioLayer | undefined, key: string, on: boolean | undefined): StudioLayer | null => { const { [key]: _, ...parts } = film(l).parts ?? {}; return withFilm(l, { parts: on === undefined ? parts : { ...parts, [key]: on } }); };
const LIM: Record<string, [number, number, string]> = { maxMin: [1, 60, 'Longest film: 1 to 60 minutes'], perDay: [0, 1000, 'Films a day: 0 to 1000'], atOnce: [1, 5, 'At the same time: 1 to 5'] };
/** What was typed: '' takes the limit out, a whole number in range sets it, anything else is said. */
export function limitOf(key: string, t: string): { v?: number; bad?: string } { if (!t.trim()) return {}; const n = Number(t), [lo, hi, say] = LIM[key]; return Number.isInteger(n) && n >= lo && n <= hi ? { v: n } : { bad: say }; }
