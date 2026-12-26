/** What differs between two saved copies of a settings layer: one row per setting, by its path. null = there was no such layer. */
export type Change = { path: string; a: string; b: string };
const isObj = (v: unknown): v is Record<string, unknown> => !!v && typeof v === 'object' && !Array.isArray(v);
/** Lists whose items have their own key (menus, tabs) are compared item by item, like the server merges them. */
const keyed = (v: unknown): v is Record<string, unknown>[] => Array.isArray(v) && v.length > 0 && v.every(x => isObj(x) && typeof x.key === 'string') && new Set(v.map(x => x.key)).size === v.length;
const open = (v: unknown): [string, unknown][] | null => keyed(v) ? v.map(x => [String(x.key), x]) : isObj(v) && Object.keys(v).length ? Object.entries(v) : null;
export const show = (v: unknown): string => v === undefined ? 'Not set' : v === true ? 'ON' : v === false ? 'OFF' : typeof v === 'string' ? (v || '(empty)') : Array.isArray(v) && !v.length ? 'None' : Array.isArray(v) && v.every(x => typeof x === 'string' || typeof x === 'number') ? v.join(', ') : JSON.stringify(v);

function flat(v: unknown, path: string, out: Map<string, unknown>) {
  const kids = open(v);
  if (kids) for (const [k, x] of kids) flat(x, path ? `${path} › ${k}` : k, out);
  else if (path) out.set(path, v);
}
export function diff(a: unknown, b: unknown): Change[] {
  const x = new Map<string, unknown>(), y = new Map<string, unknown>(); flat(a, '', x); flat(b, '', y);
  return [...new Set([...x.keys(), ...y.keys()])].sort().filter(p => JSON.stringify(x.get(p)) !== JSON.stringify(y.get(p))).map(p => ({ path: p, a: show(x.get(p)), b: show(y.get(p)) }));
}

const GROUP: Record<string, string> = { features: 'Switch', limits: 'Limit', defaults: 'Starting value', access: 'Access', auth: 'Sign-in', security: 'Security', safety: 'Safety', privacy: 'Privacy', fees: 'Fee', theme: 'Look', nav: 'Navigation', languages: 'Language', moduleNames: 'Module name', motion: 'Motion', screens: 'Screen', sections: 'Section' };
const words = (k: string) => { const w = k.replace(/[_-]+/g, ' ').replace(/([a-z0-9])([A-Z])/g, '$1 $2').trim().toLowerCase(); return w.charAt(0).toUpperCase() + w.slice(1); };
/** A setting's path in plain words for the review list: "features.mapZones" reads "Switch: Map zones". The exact path stays as the row's tooltip. */
export function plainPath(path: string): string {
  const [head, ...rest] = path.split(/\s*›\s*|\./); const g = GROUP[head] ?? GROUP[head.charAt(0).toLowerCase() + head.slice(1)];
  return g && rest.length ? `${g}: ${rest.map(words).join(', ')}` : [head, ...rest].map(words).join(', ');
}

import { careful, highImpact } from './noted';
/** UX 45: which unsaved changes are risky (money, keys, rights; they need a reason) and which switches are high impact (their word is typed).
 *  `sens` gives a feature's sensitivity from the server registry. */
export function riskyChanges(a: unknown, b: unknown, sens: (key: string) => string | undefined): { risky: string[]; high: string[] } {
  const risky: string[] = [], high: string[] = [];
  for (const c of diff(a, b)) {
    const [head, key] = c.path.split(/\s*›\s*/);
    const hi = head === 'features' && !!key && highImpact(sens(key));
    if (hi) high.push(key);
    if (hi || careful(c.path)) risky.push(c.path);
  }
  return { risky, high };
}
