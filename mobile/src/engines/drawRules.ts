// Fair draw (features.fairDraw, OFF): the check anyone can make on their own phone. The same sums as backend/app/fair_draw.py; nothing here trusts the server's answer.
import { sha256Words } from '../lib/sha256';

export const sha = (s: string): string => [...sha256Words(s)].map(w => (w >>> 0).toString(16).padStart(8, '0')).join('');
/** The number the draw gives on this turn: 1..n. */
export function numberOf(secret: string, chain: string, turn: number, n: number): number { let r = 0; for (const c of sha(`${secret}:${chain}:${turn}`)) r = (r * 16 + parseInt(c, 16)) % n; return r + 1; }
/** The running chain: it begins with the code shown at the start, and every word of every person goes in, in order. */
export const chainOf = (code: string, words: string[]): string => words.reduce((c, w) => sha(`${c}:${w}`), code);

export type Try = { number: number; turn: number; why: string };
export type Result = { code: string; secret: string; chain: string; n: number; number: number | null; turn: number; tries: Try[] };
export type Verdict = 'ok' | 'secret' | 'words' | 'number' | 'mine';
/** What the phone finds: is the secret the one behind the code of the start, do all words make this chain, is my own word in it, and does the sum give this number. */
export function verify(r: Result, words: string[], mine?: { number: number; word: string; code?: string } | null): Verdict {
  if (sha(r.secret) !== r.code || (mine?.code && mine.code !== r.code)) return 'secret';
  if (words.length !== r.n || chainOf(r.code, words) !== r.chain) return 'words';
  if (mine && words[mine.number - 1] !== mine.word) return 'mine';
  const passed = new Map(r.tries.map(t => [t.turn, t.number])), out = new Set<number>();
  for (let k = 0; k <= r.turn; k++) {
    if (out.size >= r.n) return r.number === null ? 'ok' : 'number';
    const no = numberOf(r.secret, r.chain, k, r.n); if (out.has(no)) continue;
    if (k === r.turn && r.number !== null) return no === r.number ? 'ok' : 'number';
    if (passed.get(k) !== no) return 'number'; out.add(no);
  }
  return r.number === null && out.size >= r.n ? 'ok' : 'number';
}
/** "2 days", "3 h 20 min", "45 s": the time left, in two parts at most. */
export function leftParts(ms: number): [number, 'd' | 'h' | 'm' | 's'][] {
  const s = Math.max(0, Math.ceil(ms / 1000)), d = Math.floor(s / 86400), h = Math.floor(s / 3600) % 24, m = Math.floor(s / 60) % 60;
  return d ? [[d, 'd'], ...(h ? [[h, 'h'] as [number, 'h']] : [])] : h ? [[h, 'h'], ...(m ? [[m, 'm'] as [number, 'm']] : [])] : m ? [[m, 'm'], ...(m < 5 && s % 60 ? [[s % 60, 's'] as [number, 's']] : [])] : [[s, 's']];
}
