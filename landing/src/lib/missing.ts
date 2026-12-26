/** The address this tab was opened at, when the website's server answered it with "not found" (404.html says so on <html data-missing>); else empty.
 *  A page the admin switched off is such an address. Before 26 Dec the script then drew the whole hidden page for a moment, until the switches were known. */
export const missingAt = (root: { hasAttribute(n: string): boolean } | null, path: string): string => (root?.hasAttribute('data-missing') ? path : '');
const opened = typeof document === 'undefined' ? '' : missingAt(document.documentElement, window.location.pathname);
export const isMissing = (path: string): boolean => opened !== '' && path === opened;
