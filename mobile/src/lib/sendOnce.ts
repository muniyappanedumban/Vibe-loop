/** Sending one chat message, with the network injected (test/sendOnce.test.ts).
 *  Only the POST decides whether it was sent. Refreshing the screen afterwards can fail or be slow without changing that.
 *  A POST that failed without a clear no (server error, timeout) may have arrived: sending the same words again reuses the same id, and the
 *  server keeps one copy of an id. A clear no (4xx) stored nothing, so the next try is a new message.
 *  The same words within TAP_MS, while the first POST has no answer yet, are a double tap: one send, and both callers get its result. */
export const KEEP_MS = 10 * 60_000, TAP_MS = 800, SHOW_MS = 1_500;
export const unsure = (status: number | undefined) => !status || status >= 500 || status === 408;
export function sendOnce(d: { newId(): string; now(): number; wait(ms: number): Promise<unknown> }) {
  const open = new Map<string, { id: string; at: number }>();
  const busy = new Map<string, { at: number; p: Promise<any> }>();
  const run = async <T>(key: string, post: (id: string) => Promise<T>, refresh: () => Promise<unknown>, answered: () => void): Promise<T> => {
    const old = open.get(key); const id = old && d.now() - old.at < KEEP_MS ? old.id : d.newId();
    let r: T;
    try { r = await post(id); }
    catch (e: any) { if (unsure(e?.status)) open.set(key, { id, at: d.now() }); else open.delete(key); e.sendId = id; throw e; }
    finally { answered(); }
    open.delete(key);
    await Promise.race([Promise.resolve().then(refresh).catch(() => {}), d.wait(SHOW_MS)]);   // so it is usually on screen already; never longer
    return r;
  };
  return <T>(key: string, post: (id: string) => Promise<T>, refresh: () => Promise<unknown>): Promise<T> => {
    const b = busy.get(key); if (b && d.now() - b.at < TAP_MS) return b.p;
    const me: { at: number; p: Promise<any> } = { at: d.now(), p: Promise.resolve() }; busy.set(key, me);
    return (me.p = run(key, post, refresh, () => { if (busy.get(key) === me) busy.delete(key); }));
  };
}
/** After something was saved on the server: refresh, but a failing refresh is not a failed save. */
export const shown = async (p: Promise<unknown>): Promise<void> => { try { await p; } catch { /* the next poll or event brings it */ } };
