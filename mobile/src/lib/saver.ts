/** A setting moves when the server has said yes, and shows what the server answered. A refusal leaves it. When the answer is lost nobody knows, so it is read again.
 *  One save at a time: a second tap meanwhile is not sent (it would be built from a state that is about to change). */
export function saver<T>(d: { set(v: T): void; load(): Promise<T>; fail(e: any): void; busy?(b: boolean): void }) {
  let running = false;
  return async (send: () => Promise<T>): Promise<boolean> => {
    if (running) return false; running = true; d.busy?.(true);
    try { d.set(await send()); return true; }
    catch (e: any) { d.fail(e); if (!e?.status) await d.load().then(d.set, () => {}); return false; }
    finally { running = false; d.busy?.(false); }
  };
}
