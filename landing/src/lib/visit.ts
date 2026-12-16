/** Tells our server that a page was opened, so the admin can see page-open totals. Only the site name and the path are sent:
 *  no cookie, no id, no query string. The server counts it only while the admin's "Website visit counter" switch is on. A failure is silent. */
import { useEffect } from 'react';
import { config } from '../config';

export const pathOnly = (p: string) => (p || '/').split('?')[0].split('#')[0] || '/';
export function useVisit(pathname: string): void {
  useEffect(() => {
    if (!config.apiBaseUrl || typeof fetch === 'undefined') return;
    fetch(`${config.apiBaseUrl}/public/site/visit`, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ site: 'landing', page: pathOnly(pathname) }), credentials: 'omit', keepalive: true }).catch(() => {});
  }, [pathname]);
}
