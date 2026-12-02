// R135 §10 (owner): one place that shows every switch against every scope. Pure; test/controlMatrix.test.ts.
// Scopes are the config layers (base, country:, zone:, slab:, plan:...), never lang: (they can't hold switches). A cell is what that layer
// itself says: 'on', 'off' or '' (it inherits). The effective column is what a person with no narrower layer gets: base over the code default.
export type Layers = Record<string, Record<string, unknown>>;
export type Cell = 'on' | 'off' | '';
export type MatrixRow = { sec: 'features' | 'screens'; key: string; cells: Cell[]; effective: boolean; overridden: number };

export const scopes = (layers: Layers): string[] =>
  ['base', ...Object.keys(layers).filter(k => k !== 'base' && !k.startsWith('lang:')).sort()].filter(k => k === 'base' || k in layers);

const cell = (v: unknown): Cell => (v === true ? 'on' : v === false ? 'off' : '');

/** One row per key; `fallback` is the code default when no layer sets it (features: registry default, mostly OFF; screens: ON). */
export function matrix(layers: Layers, sec: 'features' | 'screens', keys: string[], fallback: (k: string) => boolean): MatrixRow[] {
  const cols = scopes(layers);
  return keys.map(key => {
    const cells = cols.map(s => cell(((layers[s] ?? {})[sec] as Record<string, unknown> | undefined)?.[key]));
    const b = cells[0];
    return { sec, key, cells, effective: b ? b === 'on' : fallback(key), overridden: cells.slice(1).filter(Boolean).length };
  });
}

/** Rows where some narrower scope differs from base: the ones an owner most needs to see. */
export const differing = (rows: MatrixRow[]) => rows.filter(r => r.cells.slice(1).some(c => c && c !== (r.effective ? 'on' : 'off')));
