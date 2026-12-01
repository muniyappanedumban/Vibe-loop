// Maze Escape (R51): a perfect maze from a seed (depth-first carving); walls[i] = [top, right, bottom, left].
export type MZ = { w: number; h: number; walls: boolean[][]; at: number; moves: number };
function rng(seed: number) { let s = seed >>> 0 || 1; return () => ((s = (s * 1664525 + 1013904223) >>> 0) / 2 ** 32); }
export function mzNew(w: number, h: number, seed: number): MZ {
  const walls = Array.from({ length: w * h }, () => [true, true, true, true]); const seen = new Set([0]); const st = [0]; const r = rng(seed);
  while (st.length) {
    const i = st[st.length - 1], x = i % w, y = Math.floor(i / w);
    const nb = ([[0, -1, 0, 2], [1, 0, 1, 3], [0, 1, 2, 0], [-1, 0, 3, 1]] as const).map(([dx, dy, a, b]) => ({ j: (y + dy) * w + (x + dx), ok: x + dx >= 0 && x + dx < w && y + dy >= 0 && y + dy < h, a, b })).filter(n => n.ok && !seen.has(n.j));
    if (!nb.length) { st.pop(); continue; }
    const n = nb[Math.floor(r() * nb.length)]; walls[i][n.a] = false; walls[n.j][n.b] = false; seen.add(n.j); st.push(n.j);
  }
  return { w, h, walls, at: 0, moves: 0 };
}
const D = { up: [0, -1, 0], right: [1, 0, 1], down: [0, 1, 2], left: [-1, 0, 3] } as const;
export function mzMove(m: MZ, dir: keyof typeof D): MZ { const [dx, dy, wall] = D[dir]; if (m.walls[m.at][wall]) return m; return { ...m, at: m.at + dy * m.w + dx, moves: m.moves + 1 }; }
export const mzOut = (m: MZ) => m.at === m.w * m.h - 1;
