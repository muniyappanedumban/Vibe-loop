/** The VibeMoji that may be offered. `keep`: numbers that stay although hidden (the person's own pack). */
export function offered<T extends { id: number }>(all: T[], hidden: unknown, keep: readonly number[] = []): T[] {
  if (!Array.isArray(hidden) || !hidden.length) return all;
  const out = new Set(hidden.filter(n => !keep.includes(n))); return all.filter(m => !out.has(m.id));
}
