/** A form whose data arrives again (another answer, another device) while it is being written: what the person changed stays, the rest follows the new data.
 *  base: the data the form was last filled from. */
export function mergeForm<T extends Record<string, unknown>>(cur: Partial<T>, base: Partial<T> | null, next: T): T {
  const out = { ...next }; if (!base) return out;
  for (const k of Object.keys(next) as (keyof T)[]) if (cur[k] !== base[k]) out[k] = cur[k] as T[keyof T];
  return out;
}
