/** Owner 15 Dec: the desktop-chat layout rules (features.webDesk, OFF). Plain logic, used by chat/WebDesk.tsx. */
export const DESK_MIN = 1000;
/** Owner 20 Dec: a wide browser without the desk rail shows the app as one centred column (header, page and tab bar the same width). */
export const WEB_COL = 480;
export function webCol(os: string, width: number, desk: boolean) { return os === 'web' && !desk && width > WEB_COL + 40; }
/** The width a page has: the column's when the app stands in one, else the window's. */
export const pageRoom = (os: string, width: number, desk: boolean) => (webCol(os, width, desk) ? WEB_COL : width);
export function isDesk(os: string, width: number, on: boolean) { return os === 'web' && on && width >= DESK_MIN; }
/** Pages that open on the right side on a computer, beside the chat list; everything else navigates as before. */
export const PANE = new Set(['ChatRoom', 'NewChat']);
export type Pane = { name: string; params?: any } | null;
export const toPane = (name: any, params?: any): Pane => (PANE.has(name) && (name !== 'ChatRoom' || params?.id) ? { name, params } : null);
/** The list keeps its own navigation, except opening a chat or New chat: those fill the right side instead of a new page. */
export function deskNav(navigation: any, open: (p: Pane) => void) {
  const nav = Object.create(navigation);
  const go = (how: 'navigate' | 'replace' | 'push') => (name: any, params?: any) => { const p = toPane(name, params); return p ? open(p) : navigation[how](name, params); };
  nav.navigate = go('navigate'); nav.replace = go('replace'); nav.push = go('push');
  nav.goBack = () => open(null);   // the back arrow in the right side closes it, it doesn't leave the page
  return nav;
}
