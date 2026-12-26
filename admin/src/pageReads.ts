/** UX 55: what the page on the screen has read from the server: how old it is, and how to read all of it again. The frame gives the page one (ReadsCtx) and
 *  every useApi of the page stands in it; what the frame itself reads doesn't count. Pure but for the context; test/pageReads.test.ts. */
import { createContext } from 'react';
export type Read = { at: number | null; loading: boolean; reload: () => void };
export class PageReads {
  private reads = new Map<object, Read>(); private told = new Set<() => void>(); private now = { at: null as number | null, loading: false, n: 0 };
  put(who: object, r: Read) { this.reads.set(who, r); this.count(); }
  drop(who: object) { if (this.reads.delete(who)) this.count(); }
  /** at: when the oldest number on the page came, so the line never says less than it is. n: how many reads there are. */
  private count() {
    const all = [...this.reads.values()], old = all.filter(r => r.at !== null).map(r => r.at!); const next = { at: old.length ? Math.min(...old) : null, loading: all.some(r => r.loading), n: all.length };
    if (next.at === this.now.at && next.loading === this.now.loading && next.n === this.now.n) return;
    this.now = next; this.told.forEach(f => f());
  }
  get = () => this.now;
  on = (f: () => void) => { this.told.add(f); return () => { this.told.delete(f); }; };
  reload() { for (const r of [...this.reads.values()]) r.reload(); }
}
export const ReadsCtx = createContext<PageReads | null>(null);
