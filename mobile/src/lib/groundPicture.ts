// A background or a small thing of data/avatar_wear.json as a picture of its own (features.avatarUse, OFF): a layer apart from the person, chosen by hand. Pure (test/avatarUse.test.ts). The shapes stand in a box of 120 round 0,-2; the first one is the whole ground.
import type { Op } from './designKinds';
import type { Ground } from './myAvatar';
import type { Part } from './moods';
const op = (p: Part, x: number, y: number, k: number): Op => ({ t: 'path', d: p.d, ...(p.f ? { fill: p.f } : {}), ...(p.s ? { stroke: p.s, sw: p.w } : {}), ...(p.o !== undefined ? { opacity: p.o } : {}), ...(p.even ? { even: true } : {}), at: [x, y, k] });
const top = (d: string) => Number(d.match(/^M\s*-?\d*\.?\d+[\s,]*(-?\d*\.?\d+)/)?.[1] ?? 0);
/** Tall: as wide as the picture, standing at the lower edge; what hangs, hangs from the upper one. Wide: as high as the picture, side by side. */
export function groundOps(g: Pick<Ground, 'parts' | 'hang'>, w: number, h: number): Op[] {
  const [first, ...rest] = g.parts, whole: Op = { t: 'rect', x: 0, y: 0, w, h, fill: first?.f ?? '#FFFFFF' };
  if (h >= w) { const k = w / 120; return [whole, ...rest.map(p => op(p, w / 2, g.hang !== undefined && top(p.d) < g.hang ? 62 * k : h - 58 * k, k))]; }
  const k = h / 120, n = Math.ceil((w / (120 * k) - 1) / 2 - 1e-6); return [whole, ...Array.from({ length: 2 * n + 1 }, (_, i) => i - n).flatMap(i => rest.map(p => op(p, w / 2 + i * 120 * k, 62 * k, k)))];
}
/** A small thing on a clear square. */
export const thingOps = (parts: Part[], size: number): Op[] => parts.map(p => op(p, size / 2, size * 62 / 120, size / 120));
