// Public share links (#169): built from the server's public site origin (/app-config → links), never a hardcoded domain.
// Older servers without `links`: fall back to this API's own public site (<apiUrl>/_site), which serves /p/<id> and /@<handle>.
import { useConfig } from './config';
import { useSession } from './api';

export function siteBase(): string {
  const s = (useConfig.getState().cfg as any).links?.site as string | undefined;
  return (s || `${useSession.getState().apiUrl.replace(/\/+$/, '')}/_site`).replace(/\/+$/, '');
}
export const postLink = (id: string) => `${siteBase()}/p/${encodeURIComponent(id)}`;
export const profileLink = (handle: string) => `${siteBase()}/@${encodeURIComponent(handle.replace(/^@/, ''))}`;

/** Incoming links (§18): https://<site>/p/<id>, /@<handle> and vibeloop://p/<id> are resolved by the SERVER (it alone knows
 *  which hosts are ours and what is public), then opened in-app. vibeloop://open/… and QR links keep using guard.openLink.
 *  Anything the server does not recognise is ignored (never opened in a browser from here, so no open-redirect). */
export async function openIncoming(url: string | null | undefined, nav: (route: string, params?: any) => void): Promise<boolean> {
  if (!url) return false;
  if (/^vibeloop:\/\/(open|qr)\//.test(url)) { const { openLink } = require('./guard'); openLink(url); return true; }
  if (!/^(https:\/\/|vibeloop:\/\/)/.test(url)) return false;
  try {
    const { call } = require('./api');
    const r = await call('GET', `/links/resolve?url=${encodeURIComponent(url)}`);
    if (r?.route === 'PostDetail' || r?.route === 'CreatorProfile') { nav(r.route, r.params); return true; }  // only these two, whatever the server says
  } catch {}
  return false;
}
