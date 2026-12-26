// Four in a row (features.fourInRow, OFF): the rules without a screen (server: chat_games.py `_four`; test/chatParts.test.ts).
// 42 cells from the top left, 7 in a row. A cell is null, 0 (who started) or 1. A disc falls to the lowest free cell of its column.
export type Cells = (number | null)[];
export const COLS = 7, ROWS = 6;
const WAYS = [[1, 0], [0, 1], [1, 1], [1, -1]];
/** The row where a disc lands, -1 when the column is full. */
export const landing = (b: Cells, x: number): number => { for (let y = ROWS - 1; y >= 0; y--) if (b[y * COLS + x] == null) return y; return -1; };
/** The four cells that won, or null. */
export function fourOf(b: Cells): { who: number; cells: number[] } | null {
  for (let y = 0; y < ROWS; y++) for (let x = 0; x < COLS; x++) {
    const p = b[y * COLS + x]; if (p == null) continue;
    for (const [a, c] of WAYS) {
      if (x + a * 3 >= COLS || y + c * 3 >= ROWS || y + c * 3 < 0) continue;
      const cells = [0, 1, 2, 3].map(k => (y + c * k) * COLS + x + a * k); if (cells.every(i => b[i] === p)) return { who: p, cells };
    }
  }
  return null;
}
export const full = (b: Cells) => b.every(v => v != null);
/** The columns in the order the discs went in: a board from the server only says what lies where, so the newest disc is the one that is new. */
export const newDisc = (was: Cells, now: Cells): number => { const n = now.map((v, i) => (v != null && was[i] == null ? i : -1)).filter(i => i >= 0); return n.length === 1 ? n[0] : -1; };

const WORTH = [0, 1, 7, 40];
function worth(b: Cells, me: number): number {
  let s = 0;
  for (let y = 0; y < ROWS; y++) for (let x = 0; x < COLS; x++) for (const [a, c] of WAYS) {
    if (x + a * 3 >= COLS || y + c * 3 >= ROWS || y + c * 3 < 0) continue;
    let m = 0, n = 0; for (let k = 0; k < 4; k++) { const q = b[(y + c * k) * COLS + x + a * k]; if (q === me) m++; else if (q != null) n++; }
    if (m && !n) s += WORTH[Math.min(3, m)]; if (n && !m) s -= WORTH[Math.min(3, n)];
  }
  for (let y = 0; y < ROWS; y++) { const q = b[y * COLS + 3]; s += q === me ? 4 : q != null ? -4 : 0; }
  return s;
}
function look(b: Cells, deep: number, lo: number, hi: number, me: number, mine: boolean): [number, number] {
  const w = fourOf(b); if (w) return [w.who === me ? 9999 + deep : -9999 - deep, -1];
  if (!deep || full(b)) return [worth(b, me), -1];
  let at = -1;
  for (const x of [3, 2, 4, 1, 5, 0, 6]) {
    const y = landing(b, x); if (y < 0) continue; const i = y * COLS + x;
    b[i] = mine ? me : 1 - me; const v = look(b, deep - 1, lo, hi, me, !mine)[0]; b[i] = null;
    if (at < 0) at = x;
    if (mine ? v > lo : v < hi) { if (mine) lo = v; else hi = v; at = x; }
    if (lo >= hi) break;
  }
  return [mine ? lo : hi, at];
}
export type Skill = 'Easy' | 'Good' | 'Strong';
const DEPTH: Record<Skill, number> = { Easy: 1, Good: 3, Strong: 5 };
/** The phone's column. Easy also plays by chance four times in ten. */
export function phonePlays(b: Cells, me: number, skill: Skill, chance: () => number = Math.random): number {
  const open = [0, 1, 2, 3, 4, 5, 6].filter(x => landing(b, x) >= 0); if (!open.length) return -1;
  if (skill === 'Easy' && chance() < 0.4) return open[Math.min(open.length - 1, Math.floor(chance() * open.length))];
  const x = look([...b], DEPTH[skill], -1e9, 1e9, me, true)[1]; return x >= 0 ? x : open[0];
}
/** How far a falling disc is: 0 at the top, 1 in its place, with a small jump at the end. */
export const falls = (u: number) => (u < 0.7 ? (u / 0.7) ** 2 : 1 - Math.sin(((u - 0.7) / 0.3) * Math.PI) * 0.09);
