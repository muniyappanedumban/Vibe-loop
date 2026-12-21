// owner 21 Dec ideas: share my look as a short code a friend can paste (lookShare). Pure: no imports beyond the type.
import type { A11y } from './appearance';
const ICON = { thin: 't', regular: 'r', bold: 'b' } as const, TEXT = ['s', 'm', 'l', 'xl'];
export function lookCode(a: A11y): string {
  return ['LV1', TEXT.includes(a.text) ? a.text : 'm', a.contrast ? 'c' : '-', ICON[a.icons ?? 'regular'], a.corners === 'square' ? 'q' : 'o', a.colours === 'safe' ? 'k' : 'n', a.reading ? 'w' : '-'].join('.');
}
export function readLookCode(code: string): A11y | null {
  const p = code.trim().split('.'); if (p.length !== 7 || p[0] !== 'LV1' || !TEXT.includes(p[1])) return null;
  const icons = (Object.keys(ICON) as (keyof typeof ICON)[]).find(k => ICON[k] === p[3]); if (!icons) return null;
  return { text: p[1] as any, contrast: p[2] === 'c', icons, corners: p[4] === 'q' ? 'square' : 'round', colours: p[5] === 'k' ? 'safe' : 'normal', reading: p[6] === 'w' };
}
