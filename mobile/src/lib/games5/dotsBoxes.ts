// Dots & Boxes (R51): an n×n grid of boxes. Lines are 'h r c' (top edge of row r, col c; r 0..n) or 'v r c' (left edge, c 0..n).
export type DB = { n: number; lines: Record<string, number>; boxes: (number | null)[]; turn: number; players: number };
export const dbNew = (n = 3, players = 2): DB => ({ n, lines: {}, boxes: Array(n * n).fill(null), turn: 0, players });
const has = (s: DB, k: string) => k in s.lines;
export const dbValid = (s: DB, k: string) => { const m = /^([hv]) (\d+) (\d+)$/.exec(k); if (!m || has(s, k)) return false; const r = +m[2], c = +m[3];
  return m[1] === 'h' ? r <= s.n && c < s.n : r < s.n && c <= s.n; };
/** Play a line; closing a box scores it and the same player goes again. */
export function dbPlay(s: DB, k: string): DB {
  if (!dbValid(s, k) || dbOver(s)) return s;
  const lines = { ...s.lines, [k]: s.turn }; const boxes = [...s.boxes]; let scored = false;
  for (let r = 0; r < s.n; r++) for (let c = 0; c < s.n; c++) {
    const i = r * s.n + c; if (boxes[i] != null) continue;
    if ([`h ${r} ${c}`, `h ${r + 1} ${c}`, `v ${r} ${c}`, `v ${r} ${c + 1}`].every(x => x in lines)) { boxes[i] = s.turn; scored = true; }
  }
  return { ...s, lines, boxes, turn: scored ? s.turn : (s.turn + 1) % s.players };
}
export const dbOver = (s: DB) => s.boxes.every(b => b != null);
export const dbScores = (s: DB) => Array.from({ length: s.players }, (_, p) => s.boxes.filter(b => b === p).length);
