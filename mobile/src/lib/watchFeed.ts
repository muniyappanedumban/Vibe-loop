// Continuous watch (viewer part 3): which Drop is above and below, as plain rules. The list is the feed's own, already filtered by the
// server and by feedList (blocks, deletes); nothing here fetches or adds to it. Position is held by Drop id, never by index.
import { keyOf, postItems, type ViewerItem } from './viewerSet';
export type WPost = { id: string; by: string };
export type Hidden = { posts: string[]; authors: string[] };
/** What a card the person just hid means for the stream: that Drop, or (muted / less from) everything by that author. */
export const hide = (h: Hidden, p: WPost, reason: string | null): Hidden => {
  const rest = { posts: h.posts.filter(x => x !== p.id), authors: h.authors };
  if (!reason) return { ...rest, authors: rest.authors.filter(a => a !== p.by) };
  return reason === 'author' || reason === 'muted' ? { posts: rest.posts, authors: [...rest.authors.filter(a => a !== p.by), p.by] } : { ...rest, posts: [...rest.posts, p.id] };
};
/** The stream: Drops of the feed with at least one video, in feed order. */
export function watchList<T extends WPost>(feed: readonly T[], h: Hidden, abs: (u: string) => string): T[] {
  const seen = new Set<string>();
  return feed.filter(p => { if (seen.has(p.id) || h.posts.includes(p.id) || h.authors.includes(p.by)) return false; seen.add(p.id); return postItems(p, abs).some(i => i.kind === 'video'); });
}
export const at = (l: readonly WPost[], id: string) => l.findIndex(p => p.id === id);
/** Up/down. If the current Drop has left the stream: the nearest still there in the direction asked, judged by the list it was last seen in. Null = the end. */
export function neighbour(before: readonly WPost[], now: readonly WPost[], id: string, by: 1 | -1): string | null {
  const i = at(now, id); if (i >= 0) return now[i + by]?.id ?? null;
  const j = at(before, id); if (j < 0) return null;
  for (let k = j + by; k >= 0 && k < before.length; k += by) if (at(now, before[k].id) >= 0) return before[k].id;
  return null;
}
export const MAX_EMPTY = 4;
/** Ask for the next page? Near the end, when there is one and none is on its way. Pages without a new video count; after 4 in a row it stops until the person moves. */
export const wantsPage = (l: readonly WPost[], id: string, o: { more: boolean; loading: boolean; failed: boolean; empty: number }) => {
  const i = at(l, id); return o.more && !o.loading && !o.failed && o.empty < MAX_EMPTY && i >= 0 && i >= l.length - 2;
};
/** The items to draw for one Drop. One that has left the stream is one line saying so, never a neighbour in its place. */
export function watchItems(p: any | undefined, id: string, abs: (u: string) => string): ViewerItem[] {
  return p ? postItems(p, abs) : [{ key: keyOf(id, 0), kind: 'video', uri: '', state: 'gone' }];
}

/** Item 30 resume: a video in the open Drop carries the Drop's id so it can carry on where the person left it. */
export const withResume = (items: ViewerItem[], id: string, now = false): ViewerItem[] => items.map(it => ({ ...it, ...(it.kind === 'video' ? { resumeId: id } : {}), ...(now ? { resumeNow: true } : {}) }));
