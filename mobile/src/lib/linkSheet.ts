// In-app link sheet (owner 21 Dec, next phase; features.inAppBrowser, OFF). One place opens it: after the link check
// (openLinkSafely) or from a post's link bar. https only; anything else, or the switch OFF, opens outside as before.
let show: ((url: string) => void) | null = null;
export const setLinkSheet = (f: ((url: string) => void) | null) => { show = f; };
export const sheetUrlOk = (url: string) => /^https:\/\/[^\s/@]+\.[^\s/@]{2,}/i.test(url);
export function openInApp(url: string, on: boolean): boolean {
  if (!on || !show || !sheetUrlOk(url)) return false;
  show(url); return true;
}
/** Only https pages load inside; other kinds (tel:, mailto:, intent:, http:) are refused there and offered outside. */
export const staysInside = (url: string) => /^https:\/\//i.test(url) || url === 'about:blank';
