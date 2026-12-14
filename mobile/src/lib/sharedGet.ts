// Shared GET: callers asking for the same key at the same time share ONE request, and an answer is reused for `ttlMs`
// (a screen's wrapper and the screen itself no longer fetch the same thing twice). Pure, so node:test covers it.
// Put the account in the key; call `dropShared(prefix)` after a save so the next read is fresh.
type Hit = { at: number; p: Promise<unknown>; done: boolean };
const hits = new Map<string, Hit>();

export function sharedGet<T>(key: string, fetch: () => Promise<T>, ttlMs = 5000, now: () => number = Date.now): Promise<T> {
  const h = hits.get(key);
  if (h && (!h.done || now() - h.at < ttlMs)) return h.p as Promise<T>;
  const hit: Hit = { at: now(), p: null as any, done: false };
  hit.p = fetch().then(v => { hit.done = true; hit.at = now(); return v; }, e => { if (hits.get(key) === hit) hits.delete(key); throw e; });
  hits.set(key, hit);
  return hit.p as Promise<T>;
}
/** Forget every key starting with `prefix` (all of them with no prefix). */
export function dropShared(prefix = ''): void { for (const k of [...hits.keys()]) if (k.startsWith(prefix)) hits.delete(k); }
