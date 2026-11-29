// Loading and refreshing one chat's messages, with the network and the store injected (test/chatSync.test.ts).
// Rules: a list is never shortened by a slower, older answer; a newest-page load waits for a running resync instead of cancelling it;
// a failed resync keeps what is on screen and is tried again after the next good load.
import { mergePage, putMsg, PAGE, type Row } from './msgPages';
export type SyncDeps<T extends Row> = {
  page(id: string, cur?: T): Promise<T[]>;
  get(id: string): T[];
  set(id: string, rows: T[], older: boolean): void;
  older(id: string): boolean | undefined;
  account(): string | null | undefined;
  random?: () => number;
};
type C<T> = { loaded: boolean; stale: boolean; started: number; applied: number; resync: Promise<void> | null; next: Promise<void> | null; olderP: Promise<void> | null; live: Map<string, T>; sweep: number; gap: number; at: number };
export const SWEEP_MS = 60_000, SWEEP_MAX_MS = 600_000;
export const RESYNC_PAGES = 10;
export function chatSync<T extends Row>(d: SyncDeps<T>) {
  const cs = new Map<string, C<T>>();
  const of = (id: string) => { let c = cs.get(id); if (!c) cs.set(id, (c = { loaded: false, stale: false, started: 0, applied: 0, resync: null, next: null, olderP: null, live: new Map(), sweep: 0, gap: SWEEP_MS, at: 0 })); return c; };
  // An answer counts only if the same account is still active and the chat wasn't reset meanwhile.
  const guard = (id: string, c: C<T>) => { const a = d.account(); return () => d.account() === a && cs.get(id) === c; };

  async function newest(id: string) {
    const c = of(id); const ok = guard(id, c); const n = ++c.started;
    const page = await d.page(id); if (!ok() || n < c.applied) return; c.applied = n;
    const full = page.length < PAGE; const had = c.loaded ? d.get(id) : [];   // before the first load, rows come from the saved copy and may be gone
    const l = mergePage(had, page, null, full);
    d.set(id, l, !full && (l[0]?.id === page[0]?.id ? true : d.older(id) ?? true)); c.loaded = true;
    if (c.stale && !c.resync) resync(id).catch(() => {});
  }
  function open(id: string): Promise<void> {
    const c = of(id); if (!c.resync) return newest(id);
    return (c.next ??= c.resync.catch(() => {}).then(() => { c.next = null; return cs.get(id) === c ? newest(id) : undefined; }));   // any number of events → one load after it
  }
  function resync(id: string): Promise<void> {
    const c = of(id); if (c.resync) return c.resync; const ok = guard(id, c); const start = d.get(id)[0]; c.live.clear(); const n = ++c.started;
    const run = (async () => {
      let acc: T[] = [], more = true, reached = !start;
      for (let i = 0; i < RESYNC_PAGES && more && (i === 0 || !reached); i++) {
        const page = await d.page(id, acc[0]); if (!ok()) return;
        more = page.length >= PAGE; acc = acc.length ? mergePage(acc, page, acc[0], !more) : page;
        reached = !start || (!!acc[0] && acc[0].at < start.at) || acc.some(m => m.id === start.id);
      }
      if (reached && start) { const t = acc.filter(m => m.at >= start.at); if (t.length < acc.length) more = true; acc = t; }   // what was loaded, not more
      let l = mergePage(d.get(id), acc, null, true);
      c.live.forEach(m => { l = putMsg(l, m); });                                       // pushed while we were reading: newer than the pages
      c.applied = n; c.loaded = true; c.stale = false; d.set(id, l, more);
    })();
    c.stale = true;   // until it succeeds
    const p: Promise<void> = run.finally(() => { if (c.resync === p) c.resync = null; });
    return (c.resync = p);
  }
  function loadOlder(id: string): Promise<void> {
    const c = of(id); if (c.olderP) return c.olderP; const ok = guard(id, c);
    const p = (async () => {
      if (c.resync) await c.resync.catch(() => {});
      const cur = d.get(id)[0]; if (!ok() || !cur || d.older(id) === false) return;
      const page = await d.page(id, cur); if (!ok()) return;
      const l = d.get(id); if (!l.some(m => m.id === cur.id)) return;
      d.set(id, mergePage(l, page, cur, page.length < PAGE), page.length >= PAGE);
    })().finally(() => { c.olderP = null; });
    return (c.olderP = p);
  }
  /** Re-read the page that contains row i (exclusive upper row i+1). */
  async function around(id: string, i: number) {
    const c = of(id); const ok = guard(id, c); const up = d.get(id)[i + 1]; if (!up) return;
    const page = await d.page(id, up); if (!ok() || c.resync) return; const l = d.get(id);
    d.set(id, mergePage(l, l.length ? page.filter(m => m.at >= l[0].at) : page, up, page.length < PAGE || (!!page[0] && !!l[0] && page[0].at < l[0].at)), d.older(id) ?? true);
  }
  async function refreshMsg(id: string, mid: string) { const l = d.get(id); const i = l.findIndex(m => m.id === mid); if (i >= 0 && i < l.length - PAGE) await around(id, i); await open(id); }
  /** Socket down: one older page per turn, about once a minute, slower after failures. Returns whether it asked the server. */
  async function sweep(id: string, now: number): Promise<boolean> {
    const c = of(id); const l = d.get(id); if (c.resync || now < c.at) return false;
    const pages = Math.ceil((l.length - PAGE) / PAGE); if (pages < 1) return false;
    const i = l.length - PAGE * (1 + (c.sweep % pages)) - 1; const r = 0.75 + (d.random ?? Math.random)() * 0.5; c.at = now + c.gap * r;
    try { await around(id, i); c.sweep++; c.gap = SWEEP_MS; } catch { c.gap = Math.min(SWEEP_MAX_MS, c.gap * 2); c.at = now + c.gap * r; }
    return true;
  }
  return { open, resync, loadOlder, refreshMsg, sweep,
    put(id: string, m: T) { const c = cs.get(id); const l = d.get(id); if (c?.resync) c.live.set(m.id, m); if (l.some(x => x.id === m.id)) d.set(id, putMsg(l, m), d.older(id) ?? true); },
    /** The connection dropped: every loaded chat needs a resync before its older rows can be trusted. */
    markStale: () => cs.forEach(c => { if (c.loaded) c.stale = true; }),
    reset: () => cs.clear() };
}
/** Where to scroll when rows were added or removed above the reader. */
export const keepPlace = (y: number, before: number, after: number) => Math.max(0, y + after - before);
