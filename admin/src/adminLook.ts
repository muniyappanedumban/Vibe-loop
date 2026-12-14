/** The admin's look: light (as before), dark or glass (looks.css). Chosen with the picker in the top bar and kept on this browser per staff member. */
export const LOOKS: [string, string][] = [['light', 'Light'], ['dark', 'Dark'], ['glass', 'Glass']];
export type Look = 'light' | 'dark' | 'glass';
export const lookOf = (v: unknown): Look => v === 'dark' || v === 'glass' ? v : 'light';
export const lookKey = (staffId: string | null | undefined) => 'vibeloop.admin.look.' + (staffId || 'anyone');
export function readLook(staffId: string | null | undefined): Look { try { return lookOf(localStorage.getItem(lookKey(staffId))); } catch { return 'light'; } }
export function applyLook(look: Look): void {
  if (typeof document === 'undefined') return; const r = document.documentElement;
  if (look === 'light') r.removeAttribute('data-adminlook'); else r.setAttribute('data-adminlook', look);
}
export function saveLook(staffId: string | null | undefined, look: Look): void { try { localStorage.setItem(lookKey(staffId), look); } catch { /* private window: the look holds until the page is closed */ } applyLook(look); }
