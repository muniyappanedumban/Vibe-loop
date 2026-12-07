/** Every way a chat's messages are loaded, asked first: nothing is loaded or swept for a chat the vault holds closed (test/gateSync.test.ts).
 *  put() is not asked: it loads nothing, only updates rows already in memory, and a running resync needs it. */
type Sync = { open(id: string): Promise<void>; resync(id: string): Promise<void>; loadOlder(id: string): Promise<void>; refreshMsg(id: string, mid: string): Promise<void>; sweep(id: string, now: number): Promise<boolean>; put(id: string, m: any): void };
export function gateSync<S extends Sync>(s: S, may: (id: string) => boolean): S {
  const no = Promise.resolve();
  return { ...s, open: id => (may(id) ? s.open(id) : no), resync: id => (may(id) ? s.resync(id) : no), loadOlder: id => (may(id) ? s.loadOlder(id) : no),
    refreshMsg: (id, mid) => (may(id) ? s.refreshMsg(id, mid) : no), sweep: (id, now) => (may(id) ? s.sweep(id, now) : Promise.resolve(false)) };
}
