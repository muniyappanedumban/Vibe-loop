// R114 port (from e8454ee5f looks.tsx; owner 28 Nov: "100 different styles and patterns"): Adworks looks = palettes × background
// patterns, pure CSS variables and gradients (no images, no downloads). OFF by default behind the admin switch 'adworks.looks';
// the choice is kept in this browser only ('adworks.look'). Default = today's look, untouched (no attribute, no variable set).
// Contrast (WCAG AA, checked in test/looks.test.ts): the brand colour must reach 4.5:1 as link text on the surface, on the active
// nav tint (14% brand over the surface) and behind button text, in light AND dark. e8454ee5f had one colour per palette; the dark
// value here is that colour lightened just enough for the dark surfaces. Four e8454ee5f colours failed light-mode AA and were
// darkened just enough to pass: peacock #0f7c8c→#0e717f, saffron #c25a00→#a74d00, neem #2e7d32→#2b762f, marigold #a8570b→#a0530a.
export const LOOKS_FLAG = 'adworks.looks';
export const looksOn = (features: Record<string, unknown> | null | undefined) => features?.[LOOKS_FLAG] === true;
export const LOOK_KEY = 'adworks.look';

export type Palette = { key: string; name: string; light: string; dark: string; accent2: string };
export const PALETTES: Palette[] = [
  { key: 'glow', name: 'Glow violet (standard)', light: '#7b3fe4', dark: '#a57cff', accent2: '#ff5aa5' },   // today's colours exactly
  { key: 'vibeloop', name: 'VibeLoop', light: '#5b4cf5', dark: '#9187f8', accent2: '#2bd9a8' },
  { key: 'peacock', name: 'Peacock', light: '#0e717f', dark: '#5ea0a9', accent2: '#2bb39a' },
  { key: 'saffron', name: 'Saffron', light: '#a74d00', dark: '#c48854', accent2: '#f2a81d' },
  { key: 'indigo', name: 'Indigo night', light: '#3f33c9', dark: '#938de1', accent2: '#5b9bff' },
  { key: 'lotus', name: 'Lotus pink', light: '#b0306f', dark: '#cd7da4', accent2: '#ff8fb8' },
  { key: 'neem', name: 'Neem green', light: '#2b762f', dark: '#6fa272', accent2: '#8bc34a' },
  { key: 'marigold', name: 'Marigold', light: '#a0530a', dark: '#bf8c5b', accent2: '#ffb300' },
  { key: 'monsoon', name: 'Monsoon', light: '#37598c', dark: '#8196b7', accent2: '#74b9d6' },
  { key: 'kumkum', name: 'Kumkum red', light: '#b3261e', dark: '#d27f7a', accent2: '#ff7043' },
  { key: 'slate', name: 'Slate', light: '#455a64', dark: '#8c999f', accent2: '#90a4ae' },
];
/** Background patterns: very faint (alpha ≤ 0x26) so text on the page background keeps its contrast. */
export const PATTERNS: { key: string; name: string; css: (a: string, b: string) => string }[] = [
  { key: 'plain', name: 'Plain', css: () => 'none' },
  { key: 'dots', name: 'Dots', css: a => `radial-gradient(${a}22 1.2px, transparent 1.4px) 0 0/18px 18px` },
  { key: 'grid', name: 'Grid', css: a => `linear-gradient(${a}14 1px, transparent 1px) 0 0/24px 24px, linear-gradient(90deg, ${a}14 1px, transparent 1px) 0 0/24px 24px` },
  { key: 'diagonal', name: 'Diagonal lines', css: a => `repeating-linear-gradient(45deg, ${a}12 0 2px, transparent 2px 14px)` },
  { key: 'waves', name: 'Soft waves', css: (a, b) => `radial-gradient(120% 60% at 50% 0%, ${a}18, transparent 60%), radial-gradient(120% 60% at 50% 100%, ${b}14, transparent 60%)` },
  { key: 'rangoli', name: 'Rangoli', css: (a, b) => `radial-gradient(circle at 25% 25%, ${a}20 0 3px, transparent 4px) 0 0/28px 28px, radial-gradient(circle at 75% 75%, ${b}20 0 3px, transparent 4px) 0 0/28px 28px` },
  { key: 'checks', name: 'Checks', css: a => `conic-gradient(${a}0f 25%, transparent 0 50%, ${a}0f 0 75%, transparent 0) 0 0/32px 32px` },
  { key: 'aurora', name: 'Aurora', css: (a, b) => `radial-gradient(40% 50% at 20% 20%, ${a}26, transparent 70%), radial-gradient(40% 50% at 80% 70%, ${b}22, transparent 70%)` },
  { key: 'stripes', name: 'Stripes', css: a => `repeating-linear-gradient(0deg, ${a}0d 0 10px, transparent 10px 20px)` },
  { key: 'paisley', name: 'Paisley glow', css: (a, b) => `radial-gradient(30% 40% at 10% 90%, ${b}20, transparent 70%), radial-gradient(25% 35% at 90% 10%, ${a}24, transparent 70%), radial-gradient(${a}18 1px, transparent 1.2px) 0 0/22px 22px` },
];
export const LOOK_COUNT = PALETTES.length * PATTERNS.length;
export type Look = { p: string; t: string };
export const DEFAULT_LOOK: Look = { p: 'glow', t: 'plain' };
export const isDefault = (l: Look) => l.p === DEFAULT_LOOK.p && l.t === DEFAULT_LOOK.t;
/** A stored value back to a known look (anything unknown → the default). */
export function parseLook(raw: string | null): Look {
  try { const v = JSON.parse(raw ?? ''); if (PALETTES.some(x => x.key === v?.p) && PATTERNS.some(x => x.key === v?.t)) return { p: v.p, t: v.t }; } catch { /* not JSON */ }
  return DEFAULT_LOOK;
}
/** CSS variables for a look; null for the default (nothing is set, so today's look stays exactly as it is). */
export function lookVars(l: Look): Record<string, string> | null {
  if (isDefault(l)) return null;
  const pal = PALETTES.find(x => x.key === l.p)!, pat = PATTERNS.find(x => x.key === l.t)!;
  return { '--look-l': pal.light, '--look-d': pal.dark, '--look-pat-l': pat.css(pal.light, pal.accent2), '--look-pat-d': pat.css(pal.dark, pal.accent2) };
}
// WCAG relative-luminance contrast (for the tests and the picker's own check)
const lum = (h: string) => { const c = [1, 3, 5].map(i => parseInt(h.slice(i, i + 2), 16) / 255).map(v => v <= 0.03928 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4); return 0.2126 * c[0] + 0.7152 * c[1] + 0.0722 * c[2]; };
export const contrast = (a: string, b: string) => { const x = lum(a), y = lum(b); return (Math.max(x, y) + 0.05) / (Math.min(x, y) + 0.05); };
export const mixHex = (a: string, b: string, t: number) => '#' + [1, 3, 5].map(i => Math.round(parseInt(a.slice(i, i + 2), 16) * (1 - t) + parseInt(b.slice(i, i + 2), 16) * t).toString(16).padStart(2, '0')).join('');
