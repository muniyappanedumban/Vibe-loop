// The Videos page has one list for each tab (For you, Trending, Following, Fresh, Friends). An answer that comes late goes into its own tab, and a tab is found again where it was left.
export type Tab<P> = { items: P[]; next: string | null; loading: boolean; failed: boolean; /** when its first page came; 0 = never */ at: number; /** the page the person was on */ page: number };
export type Tabs<P> = Readonly<Record<string, Tab<P>>>;
/** After this long a tab asks for new videos when it is opened again. */
export const KEEP_MS = 10 * 60_000;
/** So long the page waits for the server before it shows the phone's own copy. */
export const WAIT_MS = 1200;
const EMPTY: Tab<any> = { items: [], next: null, loading: false, failed: false, at: 0, page: 0 };
export const tabOf = <P>(t: Tabs<P>, k: string): Tab<P> => t[k] ?? EMPTY;
const put = <P>(t: Tabs<P>, k: string, x: Partial<Tab<P>>): Tabs<P> => ({ ...t, [k]: { ...tabOf(t, k), ...x } });
export const asked = <P>(t: Tabs<P>, k: string): Tabs<P> => put(t, k, { loading: true });
/** It couldn't be loaded. What the tab already has stays. */
export const broke = <P>(t: Tabs<P>, k: string): Tabs<P> => put(t, k, { loading: false, failed: true });
export const left = <P>(t: Tabs<P>, k: string, page: number): Tabs<P> => put(t, k, { page });
export const cleared = <P>(t: Tabs<P>, k: string): Tabs<P> => ({ ...t, [k]: EMPTY });
/** Videos for one tab. A first page (no cursor) begins the list anew, after `keep`: what the person has already seen of the phone's own copy, so that nothing changes under their eyes.
 *  A later page counts only while the list still waits for it: after a pull to refresh the old list's next page is dropped. */
export function came<P extends { id: string }>(t: Tabs<P>, k: string, got: P[], next: string | null, cursor: string | null, now: number, keep: P[] = []): Tabs<P> {
  const was = tabOf(t, k); if (cursor && was.next !== cursor) return t;
  const base = cursor ? was.items : keep, have = new Set(base.map(p => p.id));
  return put(t, k, { items: [...base, ...got.filter(p => !have.has(p.id) && !!have.add(p.id))], next, loading: false, failed: false, at: cursor ? was.at : now });
}
/** The person hid this video: it goes from every tab. */
export const without = <P extends { id: string }>(t: Tabs<P>, id: string): Tabs<P> => Object.fromEntries(Object.entries(t).map(([k, x]) => [k, x.items.some(p => p.id === id) ? { ...x, items: x.items.filter(p => p.id !== id) } : x]));
export const stillGood = <P>(x: Tab<P>, now: number): boolean => x.items.length > 0 && now - x.at < KEEP_MS;
/** What the last page of the list says: more is coming, it couldn't be loaded, or that was all. */
export const endOf = <P>(x: Tab<P>, online: boolean): 'more' | 'failed' | 'end' => (x.loading ? 'more' : x.failed || !online ? 'failed' : x.next ? 'more' : 'end');
/** The sponsored page comes after this many videos. */
export const AD_AFTER = 3;
export type EndPage = { id: 'end'; __end: true };
/** The pages as they are swiped: the videos, one sponsored page among them, and a last page that says how it goes on. No video, no page. */
export const pagesOf = <P, A>(videos: P[], ad: A | null): (P | A | EndPage)[] => (!videos.length ? [] : [...(ad && videos.length >= AD_AFTER ? [...videos.slice(0, AD_AFTER), ad, ...videos.slice(AD_AFTER)] : videos), { id: 'end', __end: true }]);
/** Which video a page is, without the sponsored one; and back: which page a video is on. A tab is left and found again by its video, whether or not there is a sponsored page. */
export const videoAt = (page: number, ad: boolean): number => (ad && page > AD_AFTER ? page - 1 : page);
export const pageOf = (video: number, ad: boolean): number => (ad && video >= AD_AFTER ? video + 1 : video);
