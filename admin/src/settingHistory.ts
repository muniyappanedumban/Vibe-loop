// UX 46: the history of ONE setting in a settings layer, and putting just that one back. Pure; test/uxLane5.test.ts.
// The layer history (GET /admin/config/{layer}/history) keeps the whole layer before and after every save; this picks one path out of it.
export type LayerHist = { version: number; action: string; by: string; at: number; before: unknown; after: unknown };
export type OneChange = { version: number; at: number; by: string; action: string; was: unknown; now: unknown; keys: string[] };

const isObj = (v: unknown): v is Record<string, unknown> => !!v && typeof v === 'object' && !Array.isArray(v);
const read = (o: unknown, keys: string[]): unknown => keys.reduce<unknown>((x, k) => (isObj(x) ? x[k] : undefined), o);
/** The keys a dotted path stands for in this object. A switch's own name may hold a dot ("adworks.simple"), so the longest name that is there wins. */
export function keysOf(o: unknown, path: string): string[] {
  const ks = path.split('.'), out: string[] = []; let d: unknown = o;
  for (let i = 0; i < ks.length;) {
    let n = 1; if (isObj(d)) for (let j = ks.length; j > i + 1; j--) if (Object.prototype.hasOwnProperty.call(d, ks.slice(i, j).join('.'))) { n = j - i; break; }
    const k = ks.slice(i, i + n).join('.'); out.push(k); d = isObj(d) ? d[k] : undefined; i += n;
  }
  return out;
}
/** The value at a dotted path ("features.polls"); undefined when it is not set. */
export const getAt = (o: unknown, path: string): unknown => read(o, keysOf(o, path));

/** Every save that changed this one setting, newest first. */
export function historyOf(hist: LayerHist[], path: string): OneChange[] {
  return [...hist].sort((a, b) => b.version - a.version)
    .map(h => { const a = keysOf(h.before, path), b = keysOf(h.after, path), keys = a.length < b.length ? a : b;      // set on one side only: the side that has the name knows it
      return { version: h.version, at: h.at, by: h.by, action: h.action, was: read(h.before, keys), now: read(h.after, keys), keys }; })
    .filter(c => JSON.stringify(c.was) !== JSON.stringify(c.now));
}

/** The settings that changed at least once, as dotted paths down to a value (a list counts as one value). */
export function changedPaths(hist: LayerHist[]): string[] {
  const out = new Set<string>();
  const walk = (a: unknown, b: unknown, p: string) => {
    if ((isObj(a) || a == null) && (isObj(b) || b == null) && (isObj(a) || isObj(b))) {      // null: there was no such layer
      for (const k of new Set([...Object.keys(isObj(a) ? a : {}), ...Object.keys(isObj(b) ? b : {})])) walk(isObj(a) ? a[k] : undefined, isObj(b) ? b[k] : undefined, p ? `${p}.${k}` : k);
    } else if (p && JSON.stringify(a) !== JSON.stringify(b)) out.add(p);
  };
  for (const h of hist) walk(h.before, h.after, '');
  return [...out].sort();
}

/** A copy of the layer with only this setting set to `value` (undefined: not set, so the wider setting counts again). Empty groups go. */
export function withValue<T extends object>(layer: T, path: string | string[], value: unknown): T {
  const out = JSON.parse(JSON.stringify(layer ?? {})) as Record<string, unknown>; const ks = typeof path === 'string' ? keysOf(layer, path) : path; const trail: Record<string, unknown>[] = [out];
  let d = out;
  for (const k of ks.slice(0, -1)) { if (!isObj(d[k])) { if (value === undefined) return out as T; d[k] = {}; } d = d[k] as Record<string, unknown>; trail.push(d); }
  const last = ks[ks.length - 1];
  if (value === undefined) delete d[last]; else d[last] = JSON.parse(JSON.stringify(value));
  for (let i = trail.length - 1; i > 0; i--) if (!Object.keys(trail[i]).length) delete trail[i - 1][ks[i - 1]];
  return out as T;
}

/** A hidden secret can't be put back from its history: the history only shows "Hidden". */
export const canUndo = (c: Pick<OneChange, 'was' | 'now'>): boolean => c.was !== 'Hidden' && c.now !== 'Hidden';
