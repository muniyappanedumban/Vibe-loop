// A wallpaper and the look can disagree: a pale colour behind the white words of dark and glass, or a night colour behind the dark words of
// light (owner's phone, 15 Dec: Home could not be read). Then a veil of the look's own ground lies over it. Pure (tested).
import { contrast } from '../lib/contrast';
const HEX = /^#[0-9a-f]{6}$/i;
const GROUND = { dark: ['8,11,28', '#080B1C', '#FFFFFF'], light: ['255,255,255', '#FFFFFF', '#0E1838'] } as const;
const over = (bg: string, top: string, a: number) => '#' + [1, 3, 5].map(i => Math.round(parseInt(bg.slice(i, i + 2), 16) * (1 - a) + parseInt(top.slice(i, i + 2), 16) * a).toString(16).padStart(2, '0')).join('');
/** The veil for these colours (a photo: none known), or null when the words are readable as it is. */
export function wallVeil(colors: readonly string[] | null, dark: boolean): string | null {
  const [rgb, top, ink] = GROUND[dark ? 'dark' : 'light'];
  if (!colors) return `rgba(${rgb},0.72)`;
  const cs = colors.filter(c => HEX.test(c)); const ok = (a: number) => cs.every(c => contrast(ink, over(c, top, a)) >= 7);
  if (ok(0)) return null;
  for (let a = 0.3; a < 0.95; a += 0.05) if (ok(a)) return `rgba(${rgb},${a.toFixed(2)})`;
  return `rgba(${rgb},0.95)`;
}
