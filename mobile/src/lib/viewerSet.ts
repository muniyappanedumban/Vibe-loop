// The list the media viewer walks through. Position is held by KEY, never by index or address: new messages, deletes and older
// pages move indices, and a refreshed link changes the address.
export type ViewerItem = { key: string; kind: 'image' | 'video'; uri: string; caption?: string; from?: string; at?: number; durationSec?: number | null;
  state?: 'ready' | 'tap' | 'pending' | 'failed' | 'held' | 'gone'; progress?: number; note?: string; expiresAt?: number | null; preload?: boolean; edit?: any; photoEdit?: any;
  lens?: string | null; recipe?: unknown; city?: string | null; stickers?: any[] | null; over?: { text: string; color: string; y: number } | null;   // what the card draws over the media (lens, text stickers, canvas caption)
  priv?: boolean; resumeId?: string; resumeNow?: boolean };   // resumeId: the Drop's id, so a long video carries on where I stopped (item 30, features.library)   // tap: auto-download is off, nothing is fetched until asked. held: not available. note: the sentence to show. priv: private video (VideoClip gets it when it has the prop)
export const keyOf = (postId: string, i: number) => `${postId}:${i}`;
export const indexOf = (items: readonly ViewerItem[], key: string | null) => items.findIndex(i => i.key === key);
/** The neighbour, or null at the end or when the current item is no longer in the list (never a guess). */
export function step(items: readonly ViewerItem[], key: string, by: 1 | -1): string | null {
  const i = indexOf(items, key); return i < 0 ? null : items[i + by]?.key ?? null;
}
/** Where to go when the current item has left the list: the nearest one that is still there, in the direction asked, else the other way.
 *  If none of the items seen with it is left but the list isn't empty, its first; null only for an empty list (the viewer closes). */
export function after(before: readonly ViewerItem[], now: readonly ViewerItem[], key: string, by: 1 | -1 = 1): string | null {
  const i = indexOf(before, key); const fwd = i < 0 ? [] : before.slice(i + 1), bwd = i < 0 ? [] : before.slice(0, i).reverse();
  for (const x of by === 1 ? [...fwd, ...bwd] : [...bwd, ...fwd]) if (indexOf(now, x.key) >= 0) return x.key;
  return now[0]?.key ?? null;
}
/** Which ends to load more at, for the item on screen. Asked whenever the key or the list length changes, not only on a swipe. */
export function wants(items: readonly ViewerItem[], key: string, morePrev = false, moreNext = false): { prev: boolean; next: boolean } {
  const i = indexOf(items, key); return { prev: morePrev && i >= 0 && i <= 1, next: moreNext && i >= 0 && i >= items.length - 2 };
}
/** "3 of 5"; "3 of 41+" while there may be more; never a made-up total. '' for a single item. */
export function counter(items: readonly ViewerItem[], key: string, total?: number | null, more = false): string {
  const i = indexOf(items, key); if (i < 0) return '';
  const n = total ?? items.length; if (n <= 1 && !more) return '';
  return `${i + 1} of ${n}${total == null && more ? '+' : ''}`;
}
export const shown = (it: ViewerItem | undefined, now: number): 'media' | 'expired' | 'missing' | 'pending' | 'failed' | 'tap' =>
  !it || it.state === 'gone' || it.state === 'held' ? 'missing' : it.expiresAt != null && now >= it.expiresAt ? 'expired' : it.state === 'pending' ? 'pending' : it.state === 'failed' ? 'failed' : it.state === 'tap' ? 'tap' : 'media';
/** As the card draws them: the lens on every item (a Darkroom photo has its own filter instead), text stickers on a single photo, the caption on all. */
export function layers(p: any, video: boolean, i: number): Pick<ViewerItem, 'lens' | 'recipe' | 'city' | 'stickers' | 'over'> {
  const own = !video && !!p.canvas?.photos?.[i], c = p.canvas?.caption;
  return { lens: own ? null : p.lens ?? null, recipe: own ? null : p.edit?.recipe ?? null, city: video ? p.place ?? null : String(p.place ?? '').split(',').pop()!.trim() || null,
    stickers: !video && !(p.media?.length > 1) && Array.isArray(p.canvas?.stickers) ? p.canvas.stickers : null, over: typeof c?.text === 'string' && c.text ? { text: c.text, color: typeof c.color === 'string' ? c.color : '#FFFFFF', y: Number.isFinite(c.y) ? c.y : 0.5 } : null };
}
export const SIZE_MS = 15_000;   // a photo whose shape never comes is a failed photo, with its Try again
/** Where a picture of this shape is drawn inside the screen (whole, centred). Null while the shape isn't known. */
export function fitted(ar: number | null, W: number, H: number): { left: number; top: number; width: number; height: number } | null {
  if (!ar || !Number.isFinite(ar) || ar <= 0 || W <= 0 || H <= 0) return null;
  const width = Math.min(W, H * ar), height = width / ar; return { left: (W - width) / 2, top: (H - height) / 2, width, height };
}
/** A post's own media in stored order (the same edit rules as the card: the video edit belongs to the first item, photo edits by position). */
export function postItems(p: any, abs: (u: string) => string): ViewerItem[] {
  if (['thought', 'audio', 'question', 'link'].includes(p.kind) || (p.edit?.duetOf && !p.edit?.rendered)) return [];   // these have their own card, not a photo or one video
  const list: any[] = p.media?.length > 1 ? p.media : p.mediaUrl || p.media?.[0] ? [{ url: p.media?.[0]?.url ?? p.mediaUrl, kind: p.media?.[0]?.kind ?? (p.mediaKind === 'video' ? 'video' : 'image') }] : [];
  return list.filter(m => m?.url).map((m, i) => ({ key: keyOf(p.id, i), kind: m.kind === 'video' ? 'video' as const : 'image' as const, uri: abs(m.url), caption: p.text || undefined, edit: i === 0 ? p.edit ?? null : null, photoEdit: p.canvas?.photos?.[i] ?? undefined, ...layers(p, m.kind === 'video', i) }));
}
/** Owner 29 Dec (phone fault 4, "no need 3 pages to open a video"): a post with a video opens the full-screen player at once, from any card
 *  or grid, whatever the photo viewer switch (features.mediaViewer) says. Photos keep following that switch, so nothing else changes. */
export const videoPost = (p: any): boolean => !!p && (p.kind === 'motion' || p.mediaKind === 'video' || (Array.isArray(p.media) && p.media.some((m: any) => m?.kind === 'video')));
/** A profile grid as one set: every photo and video of the Drops already loaded, in grid order. Opens at the Drop tapped; null = it has none, so open the Drop. */
export function gridSet(posts: readonly any[], id: string, abs: (u: string) => string): { items: ViewerItem[]; currentKey: string } | null {
  const items = posts.flatMap(p => postItems(p, abs)); return indexOf(items, keyOf(id, 0)) < 0 ? null : { items, currentKey: keyOf(id, 0) };
}
/** Space under the video for the viewer's buttons and the clip's captions; the caption of the post sits above the bar. One place, so they can't overlap later. */
export const VIEWER_LAYOUT = { edge: 16, header: 60, buttons: 76, bar: 130, barHeight: 52 };
export const postOf = (key: string) => key.slice(0, key.lastIndexOf(':'));
/** Back from the background: close only if the CURRENT item was really on screen and its time has passed meanwhile. */
export const closeOnReturn = (it: ViewerItem | undefined, seenKey: string | null, now: number) => !!it && it.key === seenKey && it.expiresAt != null && now >= it.expiresAt;
