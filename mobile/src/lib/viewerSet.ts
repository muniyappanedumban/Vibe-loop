// The list the media viewer walks through. Position is held by KEY, never by index or address: new messages, deletes and older
// pages move indices, and a refreshed link changes the address.
export type ViewerItem = { key: string; kind: 'image' | 'video'; uri: string; caption?: string; from?: string; at?: number; durationSec?: number | null;
  state?: 'ready' | 'pending' | 'failed' | 'held' | 'gone'; progress?: number; expiresAt?: number | null; preload?: boolean; edit?: any; photoEdit?: any };
export const keyOf = (postId: string, i: number) => `${postId}:${i}`;
export const indexOf = (items: readonly ViewerItem[], key: string | null) => items.findIndex(i => i.key === key);
/** The neighbour, or null at the end or when the current item is no longer in the list (never a guess). */
export function step(items: readonly ViewerItem[], key: string, by: 1 | -1): string | null {
  const i = indexOf(items, key); return i < 0 ? null : items[i + by]?.key ?? null;
}
/** Where to go when the current item has left the list: the nearest one that was after it, else before it, in the list last seen with it. */
export function after(before: readonly ViewerItem[], now: readonly ViewerItem[], key: string): string | null {
  const i = indexOf(before, key); if (i < 0) return now[0]?.key ?? null;
  for (const x of [...before.slice(i + 1), ...before.slice(0, i).reverse()]) if (indexOf(now, x.key) >= 0) return x.key;
  return null;
}
/** "3 of 5"; "3 of 41+" while there may be more; never a made-up total. '' for a single item. */
export function counter(items: readonly ViewerItem[], key: string, total?: number | null, more = false): string {
  const i = indexOf(items, key); if (i < 0) return '';
  const n = total ?? items.length; if (n <= 1 && !more) return '';
  return `${i + 1} of ${n}${total == null && more ? '+' : ''}`;
}
export const shown = (it: ViewerItem | undefined, now: number): 'media' | 'expired' | 'missing' | 'pending' | 'failed' =>
  !it || it.state === 'gone' || it.state === 'held' ? 'missing' : it.expiresAt != null && now >= it.expiresAt ? 'expired' : it.state === 'pending' ? 'pending' : it.state === 'failed' ? 'failed' : 'media';
/** A post's own media in stored order (the same edit rules as the card: the video edit belongs to the first item, photo edits by position). */
export function postItems(p: any, abs: (u: string) => string): ViewerItem[] {
  const list: any[] = p.media?.length > 1 ? p.media : p.mediaUrl || p.media?.[0] ? [{ url: p.media?.[0]?.url ?? p.mediaUrl, kind: p.media?.[0]?.kind ?? (p.mediaKind === 'video' ? 'video' : 'image') }] : [];
  return list.filter(m => m?.url).map((m, i) => ({ key: keyOf(p.id, i), kind: m.kind === 'video' ? 'video' as const : 'image' as const, uri: abs(m.url), caption: p.text || undefined, edit: i === 0 ? p.edit ?? null : null, photoEdit: p.canvas?.photos?.[i] ?? undefined }));
}
