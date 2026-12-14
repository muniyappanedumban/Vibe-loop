// L1774 data migrations on this phone: a saved preference that no longer fits (an old app version, a removed theme, a broken
// write) falls back to the default for that field only, never the whole store. Each store says what a good value looks like.
export type Checks<T> = { [K in keyof T]?: (v: unknown) => boolean };

/** Pure: keep each saved field that passes its check, else the current default. Unknown fields are dropped. */
export function repairPrefs<T extends object>(saved: unknown, current: T, checks: Checks<T>): T {
  if (!saved || typeof saved !== 'object') return current;
  const out: any = { ...current };
  for (const k of Object.keys(checks) as (keyof T)[]) {
    const v = (saved as any)[k];
    if (v !== undefined && checks[k]!(v)) out[k] = v;
  }
  return out;
}
/** For zustand persist: { version, merge }. */
export const repaired = <T extends object>(checks: Checks<T>) => ({ version: 1, migrate: (s: unknown) => s as any, merge: (saved: unknown, current: T) => repairPrefs(saved, current, checks) });

export const isStr = (v: unknown) => typeof v === 'string';
export const isStrList = (v: unknown) => Array.isArray(v) && v.every(x => typeof x === 'string');
export const oneOf = (keys: readonly string[]) => (v: unknown) => typeof v === 'string' && keys.includes(v);
