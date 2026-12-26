import { Platform } from 'react-native';
import { useSession } from './api';
import { clearViews, isNarrow, plays, viewOf } from './mediaView';
/** A photo sent a moment ago, by its address: shown from this phone. Most of these open only with a signed address, and the answer to an upload has none. */
const sent = new Map<string, string>();
export const keepSent = (url: string, uri: string): void => { if (!url.startsWith('/media/') || plays(url)) return; sent.set(url, uri); if (sent.size > 40) sent.delete(sent.keys().next().value!); };
/** The files on this phone are deleted now: their pictures are shown from the server from here on. */
export const dropSent = (uris: string[]): void => { for (const [url, uri] of sent) if (uris.includes(uri)) sent.delete(url); };
/** 20 Dec: the CDN address for public media, from GET /media-cdn; empty = from the server as before. */
let cdn = '';
export const setMediaCdn = (base: string | null | undefined): void => { cdn = base && base.startsWith('https://') ? base.replace(/\/+$/, '') : ''; };
/** The full address to SHOW a file at: a picture's signed link for this account when the server gave one, else as it is. Never for saving or sending. */
export const showUrl = (u?: string | null): string | null => {
  if (!u) return null; const own = sent.get(u); if (own) return own; const s = useSession.getState();
  const v = u.startsWith('/media/') && (Platform.OS === 'web' || !plays(u)) ? viewOf(u, s.activeId) : u;
  if (cdn && v === u && u.startsWith('/media/') && !isNarrow(u, s.activeId)) return cdn + u;   // 20 Dec: public files only, through the CDN (features.mediaCdn OFF)
  return v.startsWith('/') ? s.apiUrl + v : v;
};
/** For a video or sound player: a file that opens only for some people is asked for with who asks; anything else is its address (a shared copy elsewhere mustn't get the sign-in). */
export const clipSource = <U extends string | null | undefined>(uri: U): U | { uri: string; headers: Record<string, string> } => {
  const s = useSession.getState(); if (!uri || Platform.OS === 'web' || !s.token || !uri.startsWith(s.apiUrl + '/media/')) return uri;
  return { uri, headers: { authorization: `Bearer ${s.token}` } };   // 20 Dec phone: our own server only. Without it a video still being checked (scan pending) answered 404 even to its owner: "This video didn't load" on Moods, stories and Blinks
};
/** Sign-out and account switch: nothing signed for the account that leaves stays in memory. */
useSession.subscribe((s, p) => { if (s.activeId !== p.activeId) clearViews(); });
