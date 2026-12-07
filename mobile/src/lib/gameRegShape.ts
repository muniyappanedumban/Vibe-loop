// Defensive reads of a /games/registry row (vibeloop9 J1, 2 Dec: R77 rows came without `modes` and with `rules` as an
// object, and GamesHub crashed on .map). Never trust the shape: unknown modes are dropped, rules become a list of lines.
export function regModes(g: { modes?: unknown }): string[] {
  return Array.isArray(g?.modes) ? g.modes.filter((m): m is string => typeof m === 'string') : [];
}
export function regRules(g: { rules?: unknown }): string[] {
  const r = g?.rules;
  if (Array.isArray(r)) return r.map(x => (typeof x === 'string' ? x : '')).filter(Boolean);
  if (typeof r === 'string') return r ? [r] : [];
  if (r && typeof r === 'object') return Object.values(r as Record<string, unknown>).flatMap(v => (Array.isArray(v) ? v : [v])).filter((x): x is string => typeof x === 'string' && !!x);
  return [];
}
