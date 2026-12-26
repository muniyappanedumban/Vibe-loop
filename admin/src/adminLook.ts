/** The admin's look: light (as before), dark or glass (looks.css), and the same three in the new look (owner 26 Dec, newlook.css: blue, sun yellow, Anek letters, round buttons). Chosen with the picker in the top bar and kept on this browser per staff member. */
export const LOOKS: [string, string][] = [['light', 'Light'], ['dark', 'Dark'], ['glass', 'Glass'], ['new', 'New light'], ['newdark', 'New dark'], ['newglass', 'New glass']];
export type Look = 'light' | 'dark' | 'glass' | 'new' | 'newdark' | 'newglass';
export const lookOf = (v: unknown): Look => (LOOKS.some(([k]) => k === v) ? v as Look : 'light');
/** Is it one of the new ones, and on which ground does it stand? */
export const partsOf = (look: Look): { fresh: boolean; ground: 'light' | 'dark' | 'glass' } => ({ fresh: look.startsWith('new'), ground: look.endsWith('dark') ? 'dark' : look.endsWith('glass') ? 'glass' : 'light' });
export const lookKey = (staffId: string | null | undefined) => 'vibeloop.admin.look.' + (staffId || 'anyone');
export function readLook(staffId: string | null | undefined): Look { try { return lookOf(localStorage.getItem(lookKey(staffId))); } catch { return 'light'; } }
export function applyLook(look: Look): void {
  if (typeof document === 'undefined') return; const r = document.documentElement;
  const { fresh, ground } = partsOf(look);
  if (ground === 'light') r.removeAttribute('data-adminlook'); else r.setAttribute('data-adminlook', ground);
  if (fresh) r.setAttribute('data-adminnew', 'on'); else r.removeAttribute('data-adminnew');
}
export function saveLook(staffId: string | null | undefined, look: Look): void { try { localStorage.setItem(lookKey(staffId), look); } catch { /* private window: the look holds until the page is closed */ } applyLook(look); }
