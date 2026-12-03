// R77 Ludo rules (generic): 4 colours × 4 pieces, 52-square ring, 5-square home lane, centre = home.
// A piece's position is counted from its own start: -1 = in the yard, 0..50 = on the ring, 51..55 = home lane, 56 = home.
// A 6 brings a piece out and rolls again; landing on another colour's lone piece sends it to the yard, except on a safe square.
// Pure, no imports (test/ludo.test.ts).
export type Ludo = { players: number[]; pos: number[][]; turn: number; roll: number | null; winner: number | null; sixes: number };
export const SAFE = new Set([0, 8, 13, 21, 26, 34, 39, 47]);   // the 4 start squares and the 4 stars (ring index)
export const HOME = 56;
export const ringOf = (colour: number, rel: number) => (rel < 0 || rel > 50 ? -1 : (rel + colour * 13) % 52);
export const ludoNew = (players: number[] = [0, 2]): Ludo => ({ players, pos: [0, 1, 2, 3].map(() => [-1, -1, -1, -1]), turn: 0, roll: null, winner: null, sixes: 0 });
const colourOf = (s: Ludo) => s.players[s.turn];
/** Which of the current colour's pieces can move with this roll. */
export function movable(s: Ludo, roll: number): number[] {
  const c = colourOf(s); return s.pos[c].map((p, i) => ({ p, i })).filter(({ p }) => (p < 0 ? roll === 6 : p + roll <= HOME)).map(({ i }) => i);
}
const next = (s: Ludo, rolledSix: boolean): Pick<Ludo, 'turn' | 'sixes'> => (rolledSix && s.sixes < 2 ? { turn: s.turn, sixes: s.sixes + 1 } : { turn: (s.turn + 1) % s.players.length, sixes: 0 });
/** Set the die. When nothing can move, the turn passes at once. */
export function ludoRoll(s: Ludo, roll: number): Ludo {
  if (s.winner != null || s.roll != null || roll < 1 || roll > 6 || !Number.isInteger(roll)) return s;
  if (!movable(s, roll).length) return { ...s, ...next(s, false), roll: null };
  return { ...s, roll };
}
export function ludoMove(s: Ludo, piece: number): Ludo {
  const roll = s.roll; if (roll == null || s.winner != null || !movable(s, roll).includes(piece)) return s;
  const c = colourOf(s); const pos = s.pos.map(r => [...r]); const from = pos[c][piece];
  const to = from < 0 ? 0 : from + roll; pos[c][piece] = to;
  let captured = false; const at = ringOf(c, to);
  if (at >= 0 && !SAFE.has(at)) for (const o of s.players) if (o !== c) pos[o].forEach((p, i) => { if (ringOf(o, p) === at) { pos[o][i] = -1; captured = true; } });
  const won = pos[c].every(p => p === HOME);
  const again = roll === 6 || captured || to === HOME;   // a 6, a capture or reaching home earns another roll
  return { ...s, pos, roll: null, winner: won ? c : null, ...(won ? { turn: s.turn, sixes: 0 } : next({ ...s }, again)) };
}

// Board drawing (15×15 grid). Ring square 0 is the left arm's start; the list walks clockwise.
const RING: [number, number][] = (() => {
  const r: [number, number][] = []; const push = (x: number, y: number) => r.push([x, y]);
  for (let x = 1; x <= 5; x++) push(x, 6); for (let y = 5; y >= 0; y--) push(6, y); push(7, 0); for (let y = 0; y <= 5; y++) push(8, y);
  for (let x = 9; x <= 14; x++) push(x, 6); push(14, 7); for (let x = 14; x >= 9; x--) push(x, 8); for (let y = 9; y <= 14; y++) push(8, y);
  push(7, 14); for (let y = 14; y >= 9; y--) push(6, y); for (let x = 5; x >= 0; x--) push(x, 8); push(0, 7); push(0, 6);
  return r;
})();
const LANE: [number, number][][] = [[1, 2, 3, 4, 5].map(x => [x, 7]), [1, 2, 3, 4, 5].map(y => [7, y]), [13, 12, 11, 10, 9].map(x => [x, 7]), [13, 12, 11, 10, 9].map(y => [7, y])] as any;
const YARD: [number, number][] = [[2.5, 2.5], [11.5, 2.5], [11.5, 11.5], [2.5, 11.5]];
/** Grid cell (column, row) of a piece; the yard spots sit in its colour's corner. */
export function cellOf(colour: number, rel: number, piece: number): [number, number] {
  if (rel < 0) { const [x, y] = YARD[colour]; return [x + (piece % 2 ? 1 : -1), y + (piece < 2 ? -1 : 1)]; }   // centred on the yard circles
  if (rel === HOME) return [7 + [-0.6, 0, 0.6, 0][colour], 7 + [0, -0.6, 0, 0.6][colour]];
  if (rel > 50) return LANE[colour][rel - 51];
  return RING[ringOf(colour, rel)];
}
export const ringCells = () => RING;
export const laneCells = (c: number) => LANE[c];
/** What a move did, for the status line's motions: a piece left the yard, sent another home to its yard, or reached the centre. */
export function ludoEvents(a: Ludo, b: Ludo, i: number) {
  const c = a.players[a.turn]; const was = a.pos[c][i], now = b.pos[c][i];
  return { out: was === -1 && now >= 0 ? 1 : 0, cap: a.players.some(o => o !== c && a.pos[o].some((p, k) => p >= 0 && b.pos[o][k] === -1)) ? 1 : 0, home: was !== HOME && now === HOME ? 1 : 0 };
}

// ---- played between phones: the server's state (backend game_rules/ludo.py) on this board
export type LudoServer = { players: string[]; steps: Record<string, number[]>; turn: string | null; pending: number | null; rolls?: number[]; rolls_n?: number; log_n?: number;
  log?: { by: string; roll: number; note?: string; token?: number; to?: number; captured?: unknown[] }[]; result?: { winner?: string | null } | null };
/** The server counts 0 = yard, 1 = the start square … 57 = home; this board counts one less. Seat number = colour. */
export function ludoFrom(v: LudoServer): Ludo {
  const players = v.players.map((_, i) => i), w = v.result?.winner; const base = ludoNew(players);
  return { ...base, pos: base.pos.map((row, c) => (v.steps[v.players[c]] ?? []).length ? v.steps[v.players[c]].map(x => x - 1) : row), turn: Math.max(0, v.players.indexOf(v.turn ?? w ?? '')), roll: v.pending, winner: w ? v.players.indexOf(w) : null };
}
/** What the last roll or move was, in words. */
export function ludoLast(v: LudoServer, name: (id: string) => string): string {
  const l = v.log?.[v.log.length - 1]; if (!l) return '';
  const did = l.note === 'no move' ? 'and nothing could move' : l.note ? 'the third 6 in a row, and lost the turn' : l.captured?.length ? 'and sent a piece back' : l.to === HOME + 1 ? 'and brought a piece home' : '';
  return `${name(l.by)} rolled ${l.roll}${did ? ` ${did}` : ''}.`.replace('6 the third', '6, the third');
}

// ---- the computer's side
/** How many squares behind a piece the nearest other colour stands, if it could land on it with one roll. */
const inReach = (s: Ludo, c: number, rel: number) => { const at = ringOf(c, rel); if (at < 0 || SAFE.has(at)) return 0;
  return s.players.filter(o => o !== c).reduce((n, o) => n + s.pos[o].filter(p => { for (let r = 1; r <= 6; r++) if (p >= 0 && ringOf(o, p + r) === at) return true; return false; }).length, 0); };
/** The piece the computer moves: send somebody back, get home, bring a piece out, and stay out of reach. Null when there is nothing to move. */
export function ludoBest(s: Ludo, ease = 0, luck = Math.random()): number | null {
  if (luck < ease * 0.15 && s.roll != null && s.winner == null) { const any = movable(s, s.roll); if (any.length) return any[Math.floor(luck / (ease * 0.15) * any.length)]; }   // made easier by staff: sometimes it doesn't think
  const roll = s.roll; if (roll == null || s.winner != null) return null; const c = colourOf(s); let best: number | null = null, top = -Infinity;
  for (const i of movable(s, roll)) {
    const n = ludoMove(s, i); const e = ludoEvents(s, n, i); const was = s.pos[c][i], now = n.pos[c][i];
    const sent = s.players.reduce((k, o) => k + (o === c ? 0 : s.pos[o].reduce((m, p, j) => m + (p >= 0 && n.pos[o][j] < 0 ? p + 10 : 0), 0)), 0);
    const v = sent * 2 + e.home * 40 + e.out * 30 + (was <= 50 && now > 50 ? 15 : 0) + now / 10 - inReach(n, c, now) * (now + 5) + inReach(s, c, was) * (was + 5);
    if (v > top) { top = v; best = i; }
  }
  return best;
}
