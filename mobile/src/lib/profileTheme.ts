/** Audit A/P2 profile themes (features.profileThemes, OFF): fixed choices, the same as backend/app/profile_theme.py. Pure (test/profileTheme.test.ts). */
import { readBubble } from '../engines/palette';
export type ProfileTheme = { colour: string; font: string; layout: string; frame?: string };
/** Cover colours when there is no cover photo or video; the first one is also the ring around the photo. */
export const COLOURS: Record<string, [string, string]> = { sunset: ['#C2410C', '#BE185D'], ocean: ['#0369A1', '#0F766E'], forest: ['#166534', '#3F6212'], berry: ['#86198F', '#4C1D95'], night: ['#1E293B', '#312E81'], gold: ['#92400E', '#713F12'] };
export const FONTS = ['serif', 'mono']; export const LAYOUTS = ['grid', 'list', 'mosaic']; export const FRAMES = ['circle', 'soft', 'square'];
/** M14 the photo frame's corner radius for a frame of `size`; null = the design's own shape. */
export const frameRadius = (t: ProfileTheme | null | undefined, size: number): number | null =>
  t?.frame === 'circle' ? size / 2 : t?.frame === 'soft' ? Math.round(size * 0.3) : t?.frame === 'square' ? Math.round(size * 0.12) : null;
export const coverColours = (t?: ProfileTheme | null) => COLOURS[t?.colour ?? ''] ?? readBubble(t?.colour) ?? null;      // or two colours of their own photo (photoColours; the server leaves them out while it is off)
/** A font every phone and browser has; nothing is downloaded. */
export const nameFont = (t: ProfileTheme | null | undefined, os: string): { fontFamily: string } | null =>
  t?.font === 'serif' ? { fontFamily: os === 'ios' ? 'Georgia' : 'serif' } : t?.font === 'mono' ? { fontFamily: os === 'ios' ? 'Menlo' : 'monospace' } : null;
/** How wide Drop number i is drawn. usual: the width without a theme. Mosaic: one wide, then two side by side. */
export const dropWidth = (t: ProfileTheme | null | undefined, i: number, usual: string): string =>
  t?.layout === 'grid' ? '32%' : t?.layout === 'list' ? '100%' : t?.layout === 'mosaic' ? (i % 3 ? '48.5%' : '100%') : usual;
/** A full-width Drop is taller, so its picture isn't cut to a strip. */
export const dropHeight = (t: ProfileTheme | null | undefined, i: number, usual: number): number => (dropWidth(t, i, '') === '100%' ? 320 : usual);
