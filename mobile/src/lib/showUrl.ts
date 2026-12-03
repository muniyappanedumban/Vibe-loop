import { Platform } from 'react-native';
import { useSession } from './api';
import { clearViews, isNarrow, plays, viewOf } from './mediaView';
/** The full address to SHOW a file at: a picture's signed link for this account when the server gave one, else as it is. Never for saving or sending. */
export const showUrl = (u?: string | null): string | null => {
  if (!u) return null; const s = useSession.getState();
  const v = u.startsWith('/media/') && (Platform.OS === 'web' || !plays(u)) ? viewOf(u, s.activeId) : u; return v.startsWith('/') ? s.apiUrl + v : v;
};
/** For a video or sound player: a file that opens only for some people is asked for with who asks; anything else is its address (a shared copy elsewhere mustn't get the sign-in). */
export const clipSource = <U extends string | null | undefined>(uri: U): U | { uri: string; headers: Record<string, string> } => {
  const s = useSession.getState(); if (!uri || Platform.OS === 'web' || !s.token || !uri.startsWith(s.apiUrl + '/media/')) return uri;
  return isNarrow(uri.slice(s.apiUrl.length), s.activeId) ? { uri, headers: { authorization: `Bearer ${s.token}` } } : uri;
};
/** Sign-out and account switch: nothing signed for the account that leaves stays in memory. */
useSession.subscribe((s, p) => { if (s.activeId !== p.activeId) clearViews(); });
