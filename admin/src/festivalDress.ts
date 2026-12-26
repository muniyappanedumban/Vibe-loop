// The festival's accent on the admin's frame (GET /admin/festivals/today, switch festivalAdmin, OFF). Not on pages about money, security, law or danger, not with the dark or glass look, not with strong contrast (index.css, .app[data-fest]).
// Each staff person can keep the usual colours, on this browser. Pure but for that one line in localStorage, so it can be tested.
import type { CSSProperties } from 'react';
import { sectionOf, subOf } from './adminSections';
export type Accent = { on: boolean; accent?: string; ink?: string; endAt?: number };
const HEX = /^#[0-9a-f]{6}$/i, rgb = (h: string) => [1, 3, 5].map(i => parseInt(h.slice(i, i + 2), 16));
const lum = (h: string) => { const [r, g, b] = rgb(h).map(v => { const c = v / 255; return c <= 0.04045 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4; }); return 0.2126 * r + 0.7152 * g + 0.0722 * b; };
export const contrast = (a: string, b: string): number => { const [x, y] = [lum(a), lum(b)].sort((m, n) => n - m); return (x + 0.05) / (y + 0.05); };
const mix = (a: string, b: string, part: number) => { const y = rgb(b); return '#' + rgb(a).map((v, i) => Math.round(v * part + y[i] * (1 - part)).toString(16).padStart(2, '0')).join(''); };
/** Pages that always keep the usual colours: somebody there decides about money, a person's safety or the whole service. */
const SECTIONS = ['06 Finance', '11 Security and audit', 'Other'], SUBS = ['Pricing and fees', 'Safety', 'Emergency', 'Keys and integrations'], PAGES = ['costs', 'incidents', 'kyc', 'staffaccess', 'accessdesk', 'roles', 'adspricing'];
export const plainPage = (slug: string): boolean => SECTIONS.includes(sectionOf(slug)) || SUBS.includes(subOf(slug)) || PAGES.includes(slug);
const CANVAS = '#f3f4f8';      // the page behind the cards (index.css --bg)
/** The variables for the frame, or null: the usual colours. White stands on the accent and the accent on the page and on its own light tone, each at 4.5 to 1 or better; a colour that can't do it is not used. */
export function dress(t: Accent | null | undefined, slug: string, off: boolean, now = Date.now()): Record<string, string> | null {
  if (!t?.on || off || plainPage(slug) || !t.accent || !HEX.test(t.accent) || (t.endAt && now >= t.endAt) || contrast(t.accent, '#ffffff') < 4.5) return null;
  let main = t.accent; for (let i = 0; i < 20 && contrast(main, CANVAS) < 4.5; i++) main = mix(main, '#000000', 0.94);
  const soft = mix(main, '#ffffff', 0.1); let ink = main; for (let i = 0; i < 20 && contrast(ink, soft) < 4.5; i++) ink = mix(ink, '#000000', 0.92);
  return { '--fest': main, '--fest-soft': soft, '--fest-ink': ink };
}
export const festStyle = (v: Record<string, string> | null) => (v ?? undefined) as CSSProperties | undefined;
const SAID = 'vl-fest-look';
export const festKey = (staffId: string | null | undefined) => 'vibeloop.admin.fest.' + (staffId || 'anyone');
export function festOff(staffId: string | null | undefined): boolean { try { return localStorage.getItem(festKey(staffId)) === 'off'; } catch { return false; } }
export function setFestOff(staffId: string | null | undefined, off: boolean): void { try { if (off) localStorage.setItem(festKey(staffId), 'off'); else localStorage.removeItem(festKey(staffId)); } catch { /* private window: it can't be kept */ } dispatchEvent(new Event(SAID)); }
export const onFestOff = (f: () => void) => { addEventListener(SAID, f); return () => removeEventListener(SAID, f); };
