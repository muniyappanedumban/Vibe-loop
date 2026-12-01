// Explore paging (vibeloop7, vibeloop2's contract): GET /feed/v2?mode=trending[&tag=…][&cursor=<next>] → { items, next }.
// Page size is the admin ranking pageSize (server side). Stop when next is null. Pure, injected fetch, so it can be tested.
export type ExploreState = { key: string; items: any[]; next: string | null; done: boolean; loading: boolean; err?: string };
export const exploreEmpty = (key: string): ExploreState => ({ key, items: [], next: null, done: false, loading: false });
export const explorePath = (tag: string | null, cursor: string | null) =>
  `/feed/v2?mode=trending${tag ? `&tag=${encodeURIComponent(tag.replace(/^#/, ''))}` : ''}${cursor ? `&cursor=${encodeURIComponent(cursor)}` : ''}`;
/** Loads the first page (cursor null) or the next one; dedupes by id; done once the server says next = null. */
export async function loadExplorePage(get: (path: string) => Promise<{ items?: any[]; next?: string | number | null }>, st: ExploreState, tag: string | null): Promise<ExploreState> {
  const first = !st.items.length && !st.done;
  if (!first && (st.done || st.next == null)) return st;
  const r = await get(explorePath(tag, first ? null : String(st.next)));
  const seen = new Set(st.items.map(p => p.id)); const add = (r.items ?? []).filter(p => p && !seen.has(p.id));
  const next = r.next == null ? null : String(r.next);
  return { ...st, items: [...st.items, ...add], next, done: next == null, loading: false, err: undefined };
}
