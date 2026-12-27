// Where things fly in the pictures of the nine timing games. Pure numbers in a 320 × 190 picture, so they can be tested; the rules and the points stay in skill.ts.
import { points, type SkillId } from './skill';
export const VW = 320, VH = 190;
export type Key = { t: number; x: number; y: number; r?: number; s?: number };
/** One throw: how good it was, and what this player already had before it (stones, squares, marbles, coins, or points for the boat). */
export type Shot = { k: number; acc: number; had: number; /** Pocket Carrom: the coins already gone, and the one this strike is about */ gone?: number[]; pick?: number };
export type Flight = { a: Key[]; b?: Key[]; ms: number };

export const HOP: [number, number][] = [[160, 164], [160, 146], [137, 129], [183, 129], [160, 112], [139, 97], [181, 97], [160, 82]];   // the eight squares, near to far
export const STONES: [number, number][] = [[92, 142], [128, 156], [160, 138], [196, 156], [230, 142]];
export const MARBLES: [number, number][] = [[160, 78], [130, 92], [190, 92], [142, 116], [178, 116], [160, 98]];
export const COINS: [number, number][] = [[160, 74], [142, 84], [178, 84], [142, 104], [178, 104], [160, 114], [124, 94], [196, 94], [160, 94]];
export const POCKETS: [number, number][] = [[88, 26], [232, 26], [88, 162], [232, 162]];
export const RINGS: [number, number][] = [[128, 74], [190, 62], [252, 82]];
/** Which carrom coin a strike takes: the queen for 50, a black for 20, a white for 10, else the next one that is left. Coin 8 is the queen, odd ones are black. */
export function pickCoin(gone: number[], pts: number): number { const left = COINS.map((_, i) => i).filter(i => !gone.includes(i)), want = left.find(i => (pts >= 50 ? i === 8 : i !== 8 && (pts >= 20 ? i % 2 === 1 : i % 2 === 0))); return want ?? left[0] ?? 0; }
const near = (c: [number, number]) => POCKETS.reduce((p, q) => (Math.hypot(q[0] - c[0], q[1] - c[1]) < Math.hypot(p[0] - c[0], p[1] - c[1]) ? q : p));
const at = <T,>(list: T[], i: number): T => list[Math.max(0, Math.min(list.length - 1, i))];
export const boatX = (score: number) => 34 + Math.max(0, Math.min(60, score)) / 60 * 246;
/** A curved throw from one point to another, `up` high in the middle. */
const arc = (x0: number, y0: number, x1: number, y1: number, up: number, r = 0, from = 0, to = 1): Key[] => [0, 0.25, 0.5, 0.75, 1].map(u => ({ t: from + (to - from) * u, x: x0 + (x1 - x0) * u, y: y0 + (y1 - y0) * u - up * 4 * u * (1 - u), r: r * u }));

export const REST: Record<SkillId, { a: Key; b?: Key }> = {
  gillidanda: { a: { t: 0, x: 74, y: 154 } }, lattu: { a: { t: 0, x: 74, y: 62, r: 20 } }, paperplane: { a: { t: 0, x: 40, y: 112, r: -12 } }, fivestones: { a: { t: 0, x: 160, y: 96 } },
  nondi: { a: { t: 0, x: 160, y: 180 } }, kancha: { a: { t: 0, x: 160, y: 172 } }, carromtarget: { a: { t: 0, x: 160, y: 148 } }, pocketcarrom: { a: { t: 0, x: 160, y: 148 } }, paperboat: { a: { t: 0, x: 34, y: 112 } } };

/** The path of what is thrown (a) and of what it moves (b). */
export function flight(id: SkillId, { acc, had, pick }: Shot): Flight {
  const won = points(id, acc) > 0, r = REST[id].a;
  switch (id) {
    case 'gillidanda': return won ? { a: arc(r.x, r.y, 96 + acc * 200, 158, 40 + acc * 70, 1080), ms: 900 } : { a: arc(r.x, r.y, 92, 158, 14, 180), ms: 450 };
    case 'lattu': return won
      ? { a: [r, { t: 0.3, x: 160, y: 122, r: 0 }, ...[0.45, 0.6, 0.75, 0.9].map((t, i) => ({ t, x: 160 + (i % 2 ? -1 : 1) * 10, y: 122, r: (i % 2 ? -1 : 1) * (14 - acc * 9) })), { t: 1, x: 160, y: 122, r: 0 }], ms: 1300 }
      : { a: [r, { t: 0.35, x: 176, y: 122, r: 10 }, { t: 0.7, x: 214, y: 126, r: 70 }, { t: 1, x: 232, y: 130, r: 98 }], ms: 800 };
    case 'paperplane': return won
      ? { a: [r, ...RINGS.slice(0, acc >= 0.8 ? 3 : acc >= 0.4 ? 2 : 1).map(([x, y], i) => ({ t: 0.3 + i * 0.2, x, y, r: i ? 8 : -6 })), { t: 1, x: Math.min(300, 170 + acc * 130), y: 150, r: 16 }], ms: 1200 }
      : { a: [r, { t: 0.4, x: 78, y: 92, r: -20 }, { t: 1, x: 104, y: 156, r: 70 }], ms: 700 };
    case 'fivestones': { const s = at(STONES, had);
      return won ? { a: [r, { t: 0.45, x: 160, y: 26, r: 180, s: 0.8 }, { t: 1, x: 160, y: 96, r: 360, s: 1 }], b: [{ t: 0, x: s[0], y: s[1] }, { t: 0.35, x: s[0], y: s[1] }, { t: 0.7, x: 172, y: 104 }, { t: 1, x: 172, y: 104 }], ms: 900 }
        : { a: [r, { t: 0.45, x: 160, y: 26, r: 180, s: 0.8 }, { t: 0.85, x: 206, y: 168, r: 420 }, { t: 1, x: 224, y: 172, r: 500 }], ms: 900 }; }
    case 'nondi': { const from = had ? at(HOP, had - 1) : [r.x, r.y] as [number, number], to = at(HOP, had);
      return won ? { a: arc(from[0], from[1], to[0], to[1], 22), ms: 480 } : { a: [...arc(from[0], from[1], to[0] + 52, to[1] + 6, 16, 0, 0, 0.8), { t: 1, x: to[0] + 52, y: to[1] + 6, r: 24 }], ms: 620 }; }
    case 'kancha': { const m = at(MARBLES, had);
      return won ? { a: [r, { t: 0.5, x: m[0], y: m[1] + 14, r: 360 }, { t: 1, x: m[0], y: m[1] + 12, r: 380 }], b: [{ t: 0, x: m[0], y: m[1] }, { t: 0.5, x: m[0], y: m[1] }, { t: 1, x: m[0] + (m[0] < 160 ? -88 : 88), y: m[1] - 34, r: 400 }], ms: 800 }
        : { a: [r, { t: 1, x: m[0] + (m[0] < 160 ? -34 : 34), y: 26, r: 720 }], ms: 800 }; }
    case 'carromtarget': case 'pocketcarrom': { const c = at(COINS, pick ?? had), p = near(c), d = Math.hypot(p[0] - c[0], p[1] - c[1]) || 1, hit = [c[0] - (p[0] - c[0]) / d * 15, c[1] - (p[1] - c[1]) / d * 15];
      return won ? { a: [r, { t: 0.4, x: hit[0], y: hit[1] }, { t: 1, x: hit[0] + 6, y: hit[1] + 8 }], b: [{ t: 0, x: c[0], y: c[1] }, { t: 0.4, x: c[0], y: c[1] }, { t: 0.92, x: p[0], y: p[1], s: 1 }, { t: 1, x: p[0], y: p[1], s: 0 }], ms: 800 }
        : { a: [r, { t: 0.5, x: 112, y: 40 }, { t: 1, x: 100, y: 100 }], ms: 700 }; }
    case 'paperboat': { const x0 = boatX(had), x1 = boatX(had + points(id, acc));
      return won ? { a: [{ t: 0, x: x0, y: 112 }, { t: 0.33, x: x0 + (x1 - x0) / 3, y: 104, r: -5 }, { t: 0.66, x: x0 + (x1 - x0) * 2 / 3, y: 118, r: 5 }, { t: 1, x: x1, y: 112, r: 0 }], ms: 900 }
        : { a: [{ t: 0, x: x0, y: 112 }, { t: 0.3, x: x0 + 12, y: 110, r: 16 }, { t: 0.6, x: x0 + 4, y: 114, r: -12 }, { t: 1, x: x1, y: 112, r: 0 }], ms: 700 }; }
  }
}
