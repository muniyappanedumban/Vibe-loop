/** Sending one chat message, with the network injected (test/sendOnce.test.ts).
 *  Only the POST decides whether it was sent. Refreshing the screen afterwards can fail or be slow without changing that.
 *  A POST that failed without a clear no (server error, timeout) may have arrived: sending the same words again reuses the same id, and the
 *  server keeps one copy of an id. A clear no (4xx) stored nothing, so the next try is a new message. */
export const KEEP_MS = 10 * 60_000, SHOW_MS = 1_500;
export const unsure = (status: number | undefined) => !status || status >= 500 || status === 408;
export function sendOnce(d: { newId(): string; now(): number; wait(ms: number): Promise<unknown> }) {
  const open = new Map<string, { id: string; at: number }>();
  return async <T>(key: string, post: (id: string) => Promise<T>, refresh: () => Promise<unknown>): Promise<T> => {
    const old = open.get(key); const id = old && d.now() - old.at < KEEP_MS ? old.id : d.newId();
    let r: T;
    try { r = await post(id); }
    catch (e: any) { if (unsure(e?.status)) open.set(key, { id, at: d.now() }); else open.delete(key); e.sendId = id; throw e; }
    open.delete(key);
    await Promise.race([Promise.resolve().then(refresh).catch(() => {}), d.wait(SHOW_MS)]);   // so it is usually on screen already; never longer
    return r;
  };
}
/** After something was saved on the server: refresh, but a failing refresh is not a failed save. */
export const shown = async (p: Promise<unknown>): Promise<void> => { try { await p; } catch { /* the next poll or event brings it */ } };
