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
