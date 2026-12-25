// UX 46: the history of ONE setting in a settings layer, and putting just that one back. Pure; test/uxLane5.test.ts.
// The layer history (GET /admin/config/{layer}/history) keeps the whole layer before and after every save; this picks one path out of it.
export type LayerHist = { version: number; action: string; by: string; at: number; before: unknown; after: unknown };
export type OneChange = { version: number; at: number; by: string; action: string; was: unknown; now: unknown };

const isObj = (v: unknown): v is Record<string, unknown> => !!v && typeof v === 'object' && !Array.isArray(v);
/** The value at a dotted path ("features.polls"); undefined when it is not set. */
export const getAt = (o: unknown, path: string): unknown => path.split('.').reduce<unknown>((x, k) => (isObj(x) ? x[k] : undefined), o);

/** Every save that changed this one setting, newest first. */
export function historyOf(hist: LayerHist[], path: string): OneChange[] {
  return [...hist].sort((a, b) => b.version - a.version)
    .map(h => ({ version: h.version, at: h.at, by: h.by, action: h.action, was: getAt(h.before, path), now: getAt(h.after, path) }))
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
export function withValue<T extends object>(layer: T, path: string, value: unknown): T {
  const out = JSON.parse(JSON.stringify(layer ?? {})) as Record<string, unknown>; const ks = path.split('.'); const trail: Record<string, unknown>[] = [out];
  let d = out;
  for (const k of ks.slice(0, -1)) { if (!isObj(d[k])) { if (value === undefined) return out as T; d[k] = {}; } d = d[k] as Record<string, unknown>; trail.push(d); }
  const last = ks[ks.length - 1];
  if (value === undefined) delete d[last]; else d[last] = JSON.parse(JSON.stringify(value));
  for (let i = trail.length - 1; i > 0; i--) if (!Object.keys(trail[i]).length) delete trail[i - 1][ks[i - 1]];
  return out as T;
}

/** A hidden secret can't be put back from its history: the history only shows "Hidden". */
export const canUndo = (c: OneChange): boolean => c.was !== 'Hidden' && c.now !== 'Hidden';
