// When the outbox tries again by itself. Bounded: after MAX tries without progress the item is "failed" and waits for Retry.
export const MAX_TRIES = 6;
export const canRetry = (status: number | undefined) => status === 408 || status === 429 || status === 401 || (status !== undefined && status >= 500 && status !== 507);
/** Milliseconds to wait before try number `tries + 1`, or null to stop. `retryAfter` = the server's Retry-After, in seconds. */
export function nextDelay(status: number | undefined, tries: number, retryAfter?: number): number | null {
  if (!canRetry(status) || tries >= MAX_TRIES || (status === 401 && tries >= 1)) return null;
  const own = Math.min(300_000, 5_000 * 2 ** tries);
  return Math.max(own, retryAfter && retryAfter > 0 ? Math.min(3600, retryAfter) * 1000 : 0);
}
/** Runs `fn` with a deadline. The promise always settles, even when the native request ignores the abort. */
export async function within<T>(ms: number, fn: (signal: AbortSignal) => Promise<T>, onTimeout: () => Error): Promise<T> {
  const ctl = new AbortController(); let timer: any;
  const late = new Promise<never>((_, no) => { timer = setTimeout(() => { no(onTimeout()); ctl.abort(); }, ms); });
  const p = fn(ctl.signal); p.catch(() => {});
  try { return await Promise.race([p, late]); } finally { clearTimeout(timer); }
}
/** One PUT: on 401 the session is renewed once and the same chunk sent again. */
export async function putOnce<R extends { status: number }>(put: () => Promise<R>, renew: () => Promise<unknown>): Promise<R> {
  const r = await put(); if (r.status !== 401) return r;
  return (await renew()) ? put() : r;
}
