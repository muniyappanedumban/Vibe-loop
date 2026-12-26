// A server answer that says the same as before must not look new: every row of a chat was drawn again after each poll, although nothing in it had changed.
const plain = (x: object) => { const p = Object.getPrototypeOf(x); return p === null || p === Object.prototype; };
const idOf = (x: unknown) => (x && typeof x === 'object' ? (x as { id?: unknown }).id : undefined);

/** The new answer, with the old objects wherever it says the same (test/keepSame.test.ts). What is new always wins; `was` is never changed.
 *  Rows are matched by their id, so one new row at the top does not make the others look new. */
export function keepSame<T>(was: unknown, now: T): T {
  if (Object.is(was, now) || !was || !now || typeof was !== 'object' || typeof now !== 'object') return now;
  if (Array.isArray(now)) {
    if (!Array.isArray(was)) return now;
    const byId = new Map(was.filter(x => idOf(x) !== undefined).map(x => [idOf(x), x]));
    const out = now.map((x, i) => { const id = idOf(x); return keepSame(id === undefined || idOf(was[i]) === id ? was[i] : byId.get(id), x); });
    return (out.length === was.length && out.every((x, i) => Object.is(x, was[i])) ? was : out) as T;
  }
  if (Array.isArray(was) || !plain(was) || !plain(now)) return now;
  const a = was as Record<string, unknown>, b = now as Record<string, unknown>, keys = Object.keys(b), out: Record<string, unknown> = {};
  let same = keys.length === Object.keys(a).length;
  for (const k of keys) { out[k] = keepSame(a[k], b[k]); if (same && !(k in a && Object.is(out[k], a[k]))) same = false; }
  return (same ? was : out) as T;
}
