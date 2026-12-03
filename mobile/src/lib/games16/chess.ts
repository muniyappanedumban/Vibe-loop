// R77 Chess rules (standard), pure, no imports (test/chess.test.ts). Moves in UCI ("e2e4", "e7e8q") to match the server validator (vibeloop6).
// Board: 64 squares, index = rank*8 + file, rank 0 = White's back rank. Pieces: "P N B R Q K" white, lower case black, "" empty.
export type Chess = { b: string[]; white: boolean; castle: string; ep: number | null; half: number; full: number; history: string[] };
const FILES = 'abcdefgh';
export const sq = (name: string) => FILES.indexOf(name[0]) + (Number(name[1]) - 1) * 8;
export const name = (i: number) => FILES[i % 8] + (Math.floor(i / 8) + 1);
const isW = (p: string) => !!p && p === p.toUpperCase();
export function chessNew(): Chess {
  const b = Array(64).fill(''); const back = 'RNBQKBNR';
  for (let f = 0; f < 8; f++) { b[f] = back[f]; b[8 + f] = 'P'; b[48 + f] = 'p'; b[56 + f] = back[f].toLowerCase(); }
  return { b, white: true, castle: 'KQkq', ep: null, half: 0, full: 1, history: [] };
}
const on = (f: number, r: number) => f >= 0 && f < 8 && r >= 0 && r < 8;
/** Squares attacked by the side `byWhite` (for check and castling). */
function attacked(b: string[], target: number, byWhite: boolean): boolean {
  const tf = target % 8, tr = Math.floor(target / 8);
  const pr = byWhite ? -1 : 1; for (const df of [-1, 1]) { const f = tf + df, r = tr + pr; if (on(f, r) && b[r * 8 + f] === (byWhite ? 'P' : 'p')) return true; }
  for (const [df, dr] of [[1, 2], [2, 1], [-1, 2], [-2, 1], [1, -2], [2, -1], [-1, -2], [-2, -1]]) { const f = tf + df, r = tr + dr; if (on(f, r) && b[r * 8 + f] === (byWhite ? 'N' : 'n')) return true; }
  for (const [df, dr] of [[1, 0], [-1, 0], [0, 1], [0, -1], [1, 1], [1, -1], [-1, 1], [-1, -1]]) {
    let f = tf + df, r = tr + dr, n = 1;
    while (on(f, r)) { const p = b[r * 8 + f]; if (p) { if (isW(p) === byWhite) { const t = p.toUpperCase(); const diag = df !== 0 && dr !== 0;
      if (t === 'Q' || (t === 'K' && n === 1) || (diag ? t === 'B' : t === 'R')) return true; } break; } f += df; r += dr; n++; }
  }
  return false;
}
export const inCheck = (s: Chess, white = s.white) => { const k = s.b.indexOf(white ? 'K' : 'k'); return k >= 0 && attacked(s.b, k, !white); };
/** Moves that ignore check (pseudo-legal), as UCI. */
function pseudo(s: Chess): string[] {
  const out: string[] = []; const { b, white } = s; const mine = (p: string) => !!p && isW(p) === white; const theirs = (p: string) => !!p && isW(p) !== white;
  const add = (a: number, t: number) => { const p = b[a].toUpperCase(); const last = Math.floor(t / 8) === (white ? 7 : 0); if (p === 'P' && last) for (const q of 'qrbn') out.push(name(a) + name(t) + q); else out.push(name(a) + name(t)); };
  for (let a = 0; a < 64; a++) { const p = b[a]; if (!mine(p)) continue; const f = a % 8, r = Math.floor(a / 8); const t = p.toUpperCase();
    if (t === 'P') { const d = white ? 1 : -1; const one = (r + d) * 8 + f;
      if (on(f, r + d) && !b[one]) { add(a, one); const two = (r + 2 * d) * 8 + f; if (r === (white ? 1 : 6) && !b[two]) add(a, two); }
      for (const df of [-1, 1]) { const ff = f + df, rr = r + d; if (!on(ff, rr)) continue; const x = rr * 8 + ff; if (theirs(b[x]) || x === s.ep) add(a, x); } }
    else if (t === 'N' || t === 'K') { const steps = t === 'N' ? [[1, 2], [2, 1], [-1, 2], [-2, 1], [1, -2], [2, -1], [-1, -2], [-2, -1]] : [[1, 0], [-1, 0], [0, 1], [0, -1], [1, 1], [1, -1], [-1, 1], [-1, -1]];
      for (const [df, dr] of steps) { const ff = f + df, rr = r + dr; if (on(ff, rr) && !mine(b[rr * 8 + ff])) add(a, rr * 8 + ff); }
      if (t === 'K') { const R0 = white ? 0 : 56; const k = white ? 'K' : 'k', q = white ? 'Q' : 'q';
        if (s.castle.includes(k) && !b[R0 + 5] && !b[R0 + 6] && !attacked(b, R0 + 4, !white) && !attacked(b, R0 + 5, !white) && !attacked(b, R0 + 6, !white)) out.push(name(R0 + 4) + name(R0 + 6));
        if (s.castle.includes(q) && !b[R0 + 3] && !b[R0 + 2] && !b[R0 + 1] && !attacked(b, R0 + 4, !white) && !attacked(b, R0 + 3, !white) && !attacked(b, R0 + 2, !white)) out.push(name(R0 + 4) + name(R0 + 2)); } }
    else { const dirs = t === 'B' ? [[1, 1], [1, -1], [-1, 1], [-1, -1]] : t === 'R' ? [[1, 0], [-1, 0], [0, 1], [0, -1]] : [[1, 0], [-1, 0], [0, 1], [0, -1], [1, 1], [1, -1], [-1, 1], [-1, -1]];
      for (const [df, dr] of dirs) { let ff = f + df, rr = r + dr; while (on(ff, rr)) { const x = rr * 8 + ff; if (mine(b[x])) break; add(a, x); if (b[x]) break; ff += df; rr += dr; } } }
  }
  return out;
}
/** Apply a UCI move without checking legality. */
function apply(s: Chess, m: string): Chess {
  const a = sq(m.slice(0, 2)), t = sq(m.slice(2, 4)); const b = [...s.b]; const p = b[a]; const T = p.toUpperCase(); const cap = !!b[t] || (T === 'P' && t === s.ep);
  if (T === 'P' && t === s.ep) b[t + (s.white ? -8 : 8)] = '';
  if (T === 'K' && Math.abs(t - a) === 2) { const rook = t > a ? a + 3 : a - 4, to = t > a ? a + 1 : a - 1; b[to] = b[rook]; b[rook] = ''; }
  b[t] = m.length === 5 ? (s.white ? m[4].toUpperCase() : m[4]) : p; b[a] = '';
  let castle = s.castle; const drop = (c: string) => { castle = castle.replace(c, ''); };
  if (p === 'K') { drop('K'); drop('Q'); } if (p === 'k') { drop('k'); drop('q'); }
  for (const [i, c] of [[0, 'Q'], [7, 'K'], [56, 'q'], [63, 'k']] as const) if (a === i || t === i) drop(c);
  const ep = T === 'P' && Math.abs(t - a) === 16 ? (a + t) / 2 : null;
  return { b, white: !s.white, castle, ep, half: T === 'P' || cap ? 0 : s.half + 1, full: s.white ? s.full : s.full + 1, history: [...s.history, m] };
}
/** Every legal move for the side to move. */
export const legal = (s: Chess): string[] => pseudo(s).filter(m => !inCheck(apply(s, m), s.white));
/** Play a legal move (a 4-letter pawn move to the last rank promotes to a queen), or return the same state. */
export function play(s: Chess, m: string): Chess {
  const L = legal(s); const mv = L.includes(m) ? m : L.includes(m + 'q') ? m + 'q' : null; return mv ? apply(s, mv) : s;
}
export function status(s: Chess): 'play' | 'check' | 'checkmate' | 'stalemate' | 'draw50' {
  const any = legal(s).length > 0; const chk = inCheck(s);
  return !any ? (chk ? 'checkmate' : 'stalemate') : s.half >= 100 ? 'draw50' : chk ? 'check' : 'play';
}
/** Legal target squares from one square (for highlighting). */
export const targets = (s: Chess, from: number) => [...new Set(legal(s).filter(m => sq(m.slice(0, 2)) === from).map(m => sq(m.slice(2, 4))))];

/** R79: the server's chess state (game_rules/chess.py: board {"e2": "P", ...}, side "w"/"b", ep "e3"/None) as this file's Chess,
 *  so the vs-computer game draws with the same board and move hints while the server judges every move. Pure. */
export function fromServer(st: any): Chess {
  const b: string[] = Array(64).fill(''); const board = st && typeof st.board === 'object' && st.board ? st.board : {};
  for (const [k, v] of Object.entries(board)) if (/^[a-h][1-8]$/.test(k) && typeof v === 'string' && /^[pnbrqkPNBRQK]$/.test(v)) b[sq(k)] = v;
  const castle = typeof st?.castle === 'string' ? st.castle.replace(/[^KQkq]/g, '') : '';
  const ep = typeof st?.ep === 'string' && /^[a-h][1-8]$/.test(st.ep) ? sq(st.ep) : null;
  const log = Array.isArray(st?.log) ? st.log : []; const history = log.map((e: any) => e?.uci).filter((u: unknown): u is string => typeof u === 'string');
  return { b, white: st?.side !== 'b', castle, ep, half: Number(st?.half) || 0, full: Number(st?.full) || 1, history };
}
/** Was the last move a castling (the king went two files) or a promotion? For the status line's motions. */
export function lastSpecial(s: Chess): 'castle' | 'promote' | null {
  const m = s.history[s.history.length - 1]; if (!m) return null; if (m.length === 5) return 'promote';
  return (s.b[sq(m.slice(2, 4))] || '').toUpperCase() === 'K' && Math.abs(m.charCodeAt(0) - m.charCodeAt(2)) === 2 ? 'castle' : null;
}
