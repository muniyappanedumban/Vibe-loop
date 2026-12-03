/** What differs between two saved copies of a settings layer: one row per setting, by its path. null = there was no such layer. */
export type Change = { path: string; a: string; b: string };
const isObj = (v: unknown): v is Record<string, unknown> => !!v && typeof v === 'object' && !Array.isArray(v);
/** Lists whose items have their own key (menus, tabs) are compared item by item, like the server merges them. */
const keyed = (v: unknown): v is Record<string, unknown>[] => Array.isArray(v) && v.length > 0 && v.every(x => isObj(x) && typeof x.key === 'string') && new Set(v.map(x => x.key)).size === v.length;
const open = (v: unknown): [string, unknown][] | null => keyed(v) ? v.map(x => [String(x.key), x]) : isObj(v) && Object.keys(v).length ? Object.entries(v) : null;
export const show = (v: unknown): string => v === undefined ? 'Not set' : v === true ? 'ON' : v === false ? 'OFF' : typeof v === 'string' ? (v || '(empty)') : JSON.stringify(v);

function flat(v: unknown, path: string, out: Map<string, unknown>) {
  const kids = open(v);
  if (kids) for (const [k, x] of kids) flat(x, path ? `${path} › ${k}` : k, out);
  else if (path) out.set(path, v);
}
export function diff(a: unknown, b: unknown): Change[] {
  const x = new Map<string, unknown>(), y = new Map<string, unknown>(); flat(a, '', x); flat(b, '', y);
  return [...new Set([...x.keys(), ...y.keys()])].sort().filter(p => JSON.stringify(x.get(p)) !== JSON.stringify(y.get(p))).map(p => ({ path: p, a: show(x.get(p)), b: show(y.get(p)) }));
}
