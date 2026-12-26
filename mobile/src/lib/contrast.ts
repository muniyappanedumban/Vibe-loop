// Curated 047: can these colours be read? The same four pairs and limits the server checks on save (backend/app/user_themes.py RULES).
export type Pal5 = { bg: string; surface: string; ink: string; primary: string; accent: string };
const lin = (v: number) => { const c = v / 255; return c <= 0.03928 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4; };
const lum = (h: string) => 0.2126 * lin(parseInt(h.slice(1, 3), 16)) + 0.7152 * lin(parseInt(h.slice(3, 5), 16)) + 0.0722 * lin(parseInt(h.slice(5, 7), 16));
export const contrast = (a: string, b: string) => { const x = lum(a), y = lum(b); return (Math.max(x, y) + 0.05) / (Math.min(x, y) + 0.05); };
/** White or dark text on this colour, whichever reads better. White when the colour isn't a plain #RRGGBB. */
export const inkOn = (bg: string) => !/^#[0-9a-f]{6}$/i.test(bg ?? '') || contrast('#FFFFFF', bg) >= contrast('#0B1F24', bg) ? '#FFFFFF' : '#0B1F24';
export const PAIRS = [['ink', 'bg', 4.5, 'Text on the background'], ['ink', 'surface', 4.5, 'Text on cards'], ['primary', '#FFFFFF', 4.5, 'White text on buttons'], ['accent', 'bg', 3, 'Highlights on the background']] as const;
export function checks(p: Pal5) {
  return PAIRS.map(([fg, bg, need, what]) => { const r = contrast(p[fg], bg === '#FFFFFF' ? bg : p[bg]); return { what, need, ratio: Math.floor(r * 10) / 10, ok: r >= need }; });   // rounded down: never shows 4.5 for a 4.46
}
/** A coloured ground for white words, made from a story's or a post's own hue: dark enough for every hue (yellow and green were 2.1 to 1). */
export const hueGround = (hue: number | null | undefined): string => `hsl(${hue ?? 260}, 55%, 28%)`;
const HEX = /^#[0-9a-f]{6}$/i;
/** The same colour, only as much darker (on a light ground) or lighter (on a dark one) as small letters need: 4.5 to 1. A colour that is fine, or no plain #RRGGBB, stays. */
export function readOn(fg: string, bg: string, need = 4.5): string {
  if (!HEX.test(fg ?? '') || !HEX.test(bg ?? '')) return fg;
  const to = contrast('#000000', bg) >= contrast('#FFFFFF', bg) ? 0 : 255, part = (i: number) => parseInt(fg.slice(i, i + 2), 16); let c = fg;
  for (let k = 0.05; contrast(c, bg) < need && k <= 1.001; k += 0.05) c = '#' + [1, 3, 5].map(i => Math.round(part(i) + (to - part(i)) * k).toString(16).padStart(2, '0')).join('');
  return c;
}
