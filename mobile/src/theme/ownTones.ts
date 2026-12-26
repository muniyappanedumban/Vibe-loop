// The quiet colours that belong to a person's own colours: grey words that can still be read on the ground and on cards, lines, tracks and soft fills. Pure (test/engines26c.test.ts).
import { contrast, type Pal5 } from '../lib/contrast';

const part = (h: string, i: number) => parseInt(h.slice(i, i + 2), 16);
/** `t` of the way from one colour to another. */
export const mix = (a: string, b: string, t: number) => '#' + [1, 3, 5].map(i => Math.round(part(a, i) + (part(b, i) - part(a, i)) * t).toString(16).padStart(2, '0')).join('').toUpperCase();
/** A ground on which white words read better than black ones: the clock of the phone, the keyboard and the greys follow it. */
export const isDeep = (bg: string) => contrast('#FFFFFF', bg) > contrast('#000000', bg);
export function tones(p: Pal5): { inkSoft: string; line: string; track: string; soft: string; accentSoft: string } {
  let inkSoft = p.ink; for (let i = 9; i > 0; i--) { const c = mix(p.ink, p.bg, i / 20); if (contrast(c, p.bg) >= 4.5 && contrast(c, p.surface) >= 4.5) { inkSoft = c; break; } }
  return { inkSoft, line: mix(p.ink, p.surface, 0.86), track: mix(p.ink, p.bg, 0.9), soft: mix(p.primary, p.surface, 0.86), accentSoft: mix(p.accent, p.surface, 0.86) };
}
