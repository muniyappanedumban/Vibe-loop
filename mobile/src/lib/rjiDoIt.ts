// RAJI "do it for me" (features.rji + rjiEverywhere + rjiDoIt, OFF). POST /rji/do only plans; this file decides what the person may tap.
// RAJI never changes a setting itself: Confirm sends the plan's own request to the route that owns the setting, and Undo sends the plan's undo.
export type Req = { method: 'PATCH' | 'PUT'; path: string; body: Record<string, unknown> };
export type Plan = { kind: 'plan' | 'same' | 'blocked' | 'choose' | 'value' | 'unknown'; say: string; id?: string; name?: string; high?: boolean; from?: unknown; to?: unknown;
  do?: Req | null; undo?: Req | null; open?: string; options?: ({ id: string; name: string } | string)[]; needsConfirm?: boolean };

const OWN = ['/me/hush-settings', '/social-prefs'];   // the only two routes a plan may name; anything else is opened as a page instead
export const safe = (r?: Req | null): r is Req => !!r && OWN.includes(r.path) && (r.method === 'PATCH' || r.method === 'PUT') && !!r.body && typeof r.body === 'object';

/** What to show under RAJI's line: confirm (one tap changes it), open (the page itself), or nothing. */
export function step(p: Plan): 'confirm' | 'open' | 'none' {
  if (p.kind === 'plan') return safe(p.do) ? 'confirm' : p.open ? 'open' : 'none';
  if ((p.kind === 'choose' || p.kind === 'value' || p.kind === 'unknown') && p.open) return 'open';
  return 'none';
}
export const canUndo = (p: Plan): boolean => p.kind === 'plan' && safe(p.do) && safe(p.undo);
export const optionNames = (p: Plan): string[] => (p.options ?? []).map(o => typeof o === 'string' ? o : o.name);
/** The value in plain words, for the line after a change: on, off, or the chosen word. */
export const word = (v: unknown): string => v === true ? 'on' : v === false ? 'off' : String(v ?? '');
