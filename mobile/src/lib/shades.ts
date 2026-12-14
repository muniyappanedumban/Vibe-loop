// Lighter and darker shades of one colour, for text on photos. Pure.
const rgb = (c: string) => [1, 3, 5].map(i => parseInt(c.slice(i, i + 2), 16));
const hex = (v: number[]) => '#' + v.map(n => Math.max(0, Math.min(255, Math.round(n))).toString(16).padStart(2, '0')).join('').toUpperCase();
/** Seven shades, light to dark; the fourth is the colour itself. White gives greys. */
export function shadesOf(c: string): string[] {
  const x = rgb(/^#[0-9a-f]{6}$/i.test(c) ? c : '#FFFFFF');
  return [0.75, 0.5, 0.25, 0, -0.25, -0.5, -0.7].map(k => hex(x.map(v => (k > 0 ? v + (255 - v) * k : v * (1 + k)))));
}
/** Black or white under this colour, whichever it reads on (the same rule as layer_export._styled_tile). */
export const underOf = (c: string) => (rgb(c).reduce((a, b) => a + b, 0) > 380 ? '#0E1838' : '#FFFFFF');
export const BLENDS: [string, string][] = [['#FFD24A', '#E83F9B'], ['#2F6BFF', '#7C5CFF'], ['#2FB67C', '#FFD24A'], ['#E4572E', '#7C5CFF'], ['#FFFFFF', '#6FA8FF']];
