// All Switches (R94 J3 F1/F2): what a switch really is when no layer sets it, and which feature keys are listed.
// The server's registry (/admin/features/registry) is the truth: an unset feature is its code default (almost always OFF), never "ON".
export type RegRow = { key: string; default: boolean };

/** A plain features.<key> (not a Hush / Glow side like "glow.x"), as it is set on config layers. */
export const isPlainKey = (k: string) => !k.includes('.');

/** Every feature key to list: the page's own list plus every plain key the server registry knows (so none is missing, e.g. savedSearches). */
export function featureKeys(own: readonly string[], reg: RegRow[] | null | undefined): string[] {
  const out = [...own]; const seen = new Set(own);
  for (const r of reg ?? []) if (isPlainKey(r.key) && !seen.has(r.key)) { seen.add(r.key); out.push(r.key); }
  return out;
}

/** ON or OFF as the app will see it. A value set on a layer wins; unset = the registry default; not in the registry = OFF (safe). */
export function featureOn(v: unknown, k: string, reg: RegRow[] | null | undefined): boolean {
  if (typeof v === 'boolean') return v;
  return reg?.find(r => r.key === k)?.default === true;
}
