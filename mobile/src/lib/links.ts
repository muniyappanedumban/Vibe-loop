// Public share links (#169): built from the server's public site origin (/app-config → links), never a hardcoded domain.
// Older servers without `links`: fall back to this API's own public site (<apiUrl>/_site), which serves /p/<id> and /@<handle>.
import { useConfig } from './config';
import { call, online, useSession } from './api';
import { parseIncoming, holder, type Parsed } from './incoming';

export function siteBase(): string {
  const s = (useConfig.getState().cfg as any).links?.site as string | undefined;
  return (s || `${useSession.getState().apiUrl.replace(/\/+$/, '')}/_site`).replace(/\/+$/, '');
}
export const postLink = (id: string) => `${siteBase()}/p/${encodeURIComponent(id)}`;
export const profileLink = (handle: string) => `${siteBase()}/@${encodeURIComponent(handle.replace(/^@/, ''))}`;

/** Incoming links (§18): https://<site>/p/<id>, /@<handle> and vibeloop://p/<id> are resolved by the SERVER (it alone knows
 *  which hosts are ours and what is public), then opened in-app. vibeloop://open/… and QR links must pass the allow-list in
 *  incoming.ts. Anything else is ignored (never opened in a browser from here, so no open-redirect). Signed out: the link waits. */
const held = holder(); let unsub: (() => void) | null = null;
type Nav = (route: string, params?: any) => void;
export async function openIncoming(url: string | null | undefined, nav: Nav): Promise<boolean> {
  const p = parseIncoming(url); if (!p) return false;
  if (!online()) {
    held.put(p);
    unsub?.(); unsub = useSession.subscribe(() => { if (!online()) return; unsub?.(); unsub = null; const w = held.take(); if (w) setTimeout(() => { open(w, nav); }, 600); });   // after sign-in has put its own screen up
    return false;
  }
  return open(p, nav);
}
async function open(p: NonNullable<Parsed>, nav: Nav): Promise<boolean> {
  if (p.kind === 'open') { nav(p.target.route, p.target.params); return true; }
  try {
    const r = await call<any>('GET', `/links/resolve?url=${encodeURIComponent(p.url)}`);
    if (r?.route === 'PostDetail' || r?.route === 'CreatorProfile') { nav(r.route, r.params); return true; }  // only these two, whatever the server says
  } catch {}
  return false;
}
