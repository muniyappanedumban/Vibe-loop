// Maths, step by step (features.mathSteps, OFF; owner yes 26 Dec 2026): a school problem, typed or read from a photo, worked out line by line with a reason for each line.
// Exact numbers only (a fraction stays a fraction), no guessing and no model: what it can't do it says. The reasons are keys; the page has the words (Maths.tsx). Pure (test/engines26m.test.ts).
import { plain } from './core';

export type Kind = 'sum' | 'factors' | 'line' | 'two' | 'square';
/** The class in which each kind is usually learned: the admin says up to which class it helps. */
export const CLASS: Record<Kind, number> = { sum: 5, factors: 5, line: 7, two: 9, square: 10 };
export type Why = { k: string; v?: Record<string, string> };
/** `show`: the whole line now. `calc`: the small sum that was just done. */
export type Step = { show: string; calc?: string; why: Why };
export type Fault = 'empty' | 'unclear' | 'hard' | 'big' | 'zero' | 'class';
export type Solved = { kind: Kind; ask: string; steps: Step[]; answer: string; about?: string; check?: string; end: 'one' | 'none' | 'any'; values: { s: string; v: number }[] };
export class Stop extends Error { code: Fault; constructor(code: Fault) { super(code); this.code = code; } }

// ---------------------------------------------------------------- exact numbers
export type Num = { n: number; d: number };
const gcd = (a: number, b: number): number => { a = Math.abs(a); b = Math.abs(b); while (b) [a, b] = [b, a % b]; return a; };
const lcm = (a: number, b: number) => Math.abs(a / (gcd(a, b) || 1) * b);
export const num = (n: number, d = 1): Num => { if (d === 0) throw new Stop('zero'); if (!Number.isSafeInteger(n) || !Number.isSafeInteger(d)) throw new Stop('big'); const g = (gcd(n, d) || 1) * (d < 0 ? -1 : 1); return { n: n / g || 0, d: d / g }; };
const add = (a: Num, b: Num) => num(a.n * b.d + b.n * a.d, a.d * b.d), sub = (a: Num, b: Num) => num(a.n * b.d - b.n * a.d, a.d * b.d), mul = (a: Num, b: Num) => num(a.n * b.n, a.d * b.d), div = (a: Num, b: Num) => num(a.n * b.d, a.d * b.n);
const ZERO = num(0), ONE = num(1), neg = (a: Num) => num(-a.n, a.d), is = (a: Num, n: number) => a.d === 1 && a.n === n;
function pow(a: Num, e: Num): Num { if (e.d !== 1 || Math.abs(e.n) > 12) throw new Stop('hard'); let r = ONE; for (let i = 0; i < Math.abs(e.n); i++) r = mul(r, a); return e.n < 0 ? div(ONE, r) : r; }
const root = (n: number) => { const r = Math.round(Math.sqrt(n)); return r * r === n ? r : null; };
/** Ends after a few places (1/8 does, 1/3 doesn't). */
const ends = (a: Num) => { let d = a.d; while (d % 2 === 0) d /= 2; while (d % 5 === 0) d /= 5; return d === 1; };
const minus = (s: string) => s.replace(/^-/, '−');
const dec = (a: Num) => minus(String(Number((a.n / a.d).toFixed(8))));
/** 5, −2, 3/4. With decimals in the problem also 0.75, as long as the number ends. */
export const text = (a: Num, point = false) => (a.d === 1 ? minus(String(a.n)) : point && ends(a) ? dec(a) : `${minus(String(a.n))}/${a.d}`);

// ---------------------------------------------------------------- reading what was typed
type Op = '+' | '-' | '*' | '/' | '^' | 'of';
type Node = { t: 'n'; v: Num } | { t: 'v'; s: string } | { t: 'o'; o: Op; a: Node; b: Node; par?: boolean; tight?: boolean; near?: boolean } | { t: '-'; a: Node; par?: boolean } | { t: '%'; a: Node } | { t: 'r'; a: Node };
/** Other writings of the same signs, digits of our own scripts, 1,20,000, 2 1/3, 15 % of 240. */
export function clean(s: string): string {
  let t = plain(s).replace(/\s*\n+\s*/g, ' ; ').replace(/²/g, '^2').replace(/³/g, '^3').normalize('NFKC').replace(/⁄/g, '/').replace(/[−–—]/g, '-').replace(/[×·∙⋅\u2715\u2716]/g, '*').replace(/÷/g, ':').replace(/√/g, ' sqrt ').replace(/[{[]/g, '(').replace(/[}\]]/g, ')').replace(/\*\*/g, '^').toLowerCase();
  t = t.replace(/(\d),(?=\d{2,3}(?!\d))/g, '$1').replace(/([\d)])\s*x\s*(?=[\d(])/g, (m, a) => (/=/.test(t) || /[a-z]/.test(t.replace(/\bof\b|sqrt/g, '').replace(/([\d)])\s*x\s*(?=[\d(])/g, '')) ? m : `${a}*`)); return t.replace(/(?<![\d./])(\d+)\s+(\d+)\s*\/\s*(\d+)(?!\d)/g, '($1+$2/$3)').replace(/\s+/g, ' ').trim();
}
type Tok = { k: 'n'; v: Num; whole: boolean } | { k: 'v'; s: string } | { k: 's'; s: string };
let point = false;      // the problem has a decimal point, so answers are written with one too
function tokens(s: string): Tok[] {
  const out: Tok[] = []; const re = /(\d+(?:\.\d+)?|\.\d+)|sqrt|of|[a-z]|[-+*/:^()%=]|\S/g; let m: RegExpExecArray | null;
  while ((m = re.exec(s))) {
    const x = m[0]; if (m[1]) { const [a, b = ''] = x.split('.'); if (b) point = true; if (a.length + b.length > 15) throw new Stop('big'); out.push({ k: 'n', v: num(Number((a || '0') + b), 10 ** b.length), whole: !b }); } else if (x === 'sqrt' || x === 'of') out.push({ k: 's', s: x }); else if (/[a-z]/.test(x)) out.push({ k: 'v', s: x }); else if (/[-+*/:^()%=]/.test(x)) out.push({ k: 's', s: x }); else throw new Stop('unclear');
  } return out;
}
function read(s: string): Node {
  const t = tokens(s); let i = 0; const at = (x: string) => { const y = t[i]; return y?.k === 's' && y.s === x; }, take = (x: string) => { if (at(x)) { i++; return true; } return false; };
  const starts = () => { const x = t[i]; return !!x && (x.k !== 's' || x.s === '(' || x.s === 'sqrt'); };
  const sum = (): Node => { let a = term(); for (;;) { if (take('+')) a = { t: 'o', o: '+', a, b: term() }; else if (take('-')) a = { t: 'o', o: '-', a, b: term() }; else return a; } };
  const term = (): Node => { let a = part(); for (;;) { if (take('*')) a = { t: 'o', o: '*', a, b: part() }; else if (take('/') || take(':')) a = { t: 'o', o: '/', a, b: part() }; else if (starts()) a = { t: 'o', o: '*', a, b: part(), near: true }; else return a; } };
  const part = (): Node => { let a = sign(); while (take('of')) a = { t: 'o', o: 'of', a, b: sign() }; return a; };
  const sign = (): Node => { if (take('-')) { const a = sign(); return a.t === 'n' ? { t: 'n', v: neg(a.v) } : { t: '-', a }; } if (take('+')) return sign(); return power(); };
  const power = (): Node => { let a = atom(); while (take('%')) a = { t: '%', a }; if (take('^')) { const m = take('-'), x = t[i]; const b: Node = x?.k === 'n' ? (i++, { t: 'n', v: m ? neg(x.v) : x.v }) : m ? { t: '-', a: atom() } : atom(); return { t: 'o', o: '^', a, b }; } return a; };
  const atom = (): Node => {
    const x = t[i++]; if (!x) throw new Stop('unclear'); if (x.k === 'v') return { t: 'v', s: x.s };
    if (x.k === 'n') { const y = t[i + 1]; if (x.whole && at('/') && y?.k === 'n' && y.whole && !(t[i + 2]?.k === 's' && (t[i + 2] as any).s === '^')) { i += 2; if (!y.v.n) throw new Stop('zero'); return x.v.n % y.v.n ? { t: 'n', v: num(x.v.n, y.v.n) } : { t: 'o', o: '/', a: { t: 'n', v: x.v }, b: { t: 'n', v: y.v }, tight: true }; } return { t: 'n', v: x.v }; }
    if (x.s === '(') { const a = sum(); if (!take(')')) throw new Stop('unclear'); return a.t === 'o' || a.t === '-' ? { ...a, par: true } : a; }
    if (x.s === 'sqrt') return { t: 'r', a: atom() }; throw new Stop('unclear');
  };
  const n = sum(); if (i < t.length) throw new Stop('unclear'); return n;
}
const vars = (n: Node, out = new Set<string>()): Set<string> => { if (n.t === 'v') out.add(n.s); else if (n.t === 'o') { vars(n.a, out); vars(n.b, out); } else if (n.t !== 'n') vars(n.a, out); return out; };
const PREC: Record<Op, number> = { '+': 1, '-': 1, '*': 2, '/': 2, of: 3, '^': 4 }, UP: Record<string, string> = { 2: '²', 3: '³' };
/** Written the way a school book writes it. */
function show(n: Node, over = 0, right = false): string {
  if (n.t === 'n') { const s = text(n.v, point); return (n.v.n < 0 && (over > 1 || right)) || (n.v.d > 1 && over >= 2 && !(point && ends(n.v))) ? `(${s})` : s; } if (n.t === 'v') return n.s; if (n.t === '%') return `${show(n.a, 4)}%`; if (n.t === 'r') return `√${n.a.t === 'o' || n.a.t === '-' ? `(${show({ ...n.a, par: false })})` : show(n.a, 4)}`;
  if (n.t === '-') { const s = `−${show(n.a, 2)}`; return n.par || over ? `(${s})` : s; }
  const p = PREC[n.o]; let s: string;
  if (n.o === '^') s = show(n.a, 5) + (n.b.t === 'n' && UP[text(n.b.v)] ? UP[text(n.b.v)] : `^${show(n.b, 5)}`);
  else if (n.o === '*' && n.near && !/^[\d−]/.test(show(n.b, 2, true))) { const m = n.a.t === 'n' && n.a.v.n < 0 && n.a.v.d === 1; s = `${m ? show(n.a) : show(n.a, 2)}${show(n.b, 3)}`; if (m && (right || over > 1)) return `(${s})`; } else if (n.o === '/' && (n.tight || vars(n).size)) s = `${show(n.a, 3)}/${show(n.b, 4)}`;
  else s = `${show(n.a, p)} ${{ '+': '+', '-': '−', '*': '×', '/': '÷', of: 'of', '^': '' }[n.o]} ${show(n.b, p + (n.o === '-' || n.o === '/' || n.o === '*' ? 0.5 : 0), true)}`;
  return n.par || p < over ? `(${s})` : s;
}

// ---------------------------------------------------------------- sums, in the order of the rules: brackets, of and powers, times and divide, plus and minus
const done = (n: Node): Num | null => (n.t === 'n' ? n.v : null);
type Spot = { n: Node; deep: number; prec: number; put: (x: Node) => void };
function spots(n: Node, deep: number, put: (x: Node) => void, out: Spot[]): void {
  if (n.t === 'n' || n.t === 'v') return; const d = deep + ('par' in n && n.par ? 1 : 0) + (n.t === 'r' ? 1 : 0);
  if (n.t === 'o') { spots(n.a, d, x => { n.a = x; }, out); spots(n.b, d, x => { n.b = x; }, out); if (done(n.a) && done(n.b)) out.push({ n, deep: d, prec: n.tight ? 5 : PREC[n.o], put }); } else { spots(n.a, d, x => { (n as any).a = x; }, out); if (done(n.a)) out.push({ n, deep: n.t === 'r' ? d - 1 : d, prec: n.t === '-' ? 1.5 : 5, put }); }
}
const T = (a: Num) => text(a, point), P = (a: Num) => (a.n < 0 ? `(${T(a)})` : T(a));
/** One small sum with everything that is done on the way, and why. */
function little(n: Node): { v: Num; calc: string; why: Why } {
  if (n.t === '%') { const a = done(n.a)!, v = div(a, num(100)); return { v, calc: `${T(a)}% = ${T(a)}/100${v.d === 100 && !point ? '' : ` = ${T(v)}`}`, why: { k: 'percent' } }; }
  if (n.t === 'r') { const a = done(n.a)!, x = root(a.n), y = root(a.d); if (a.n < 0 || x === null || y === null) throw new Stop('hard'); const v = num(x, y); return { v, calc: `√${P(a)} = ${T(v)}`, why: { k: 'root', v: { a: T(v), b: T(a) } } }; }
  if (n.t === '-') { const a = neg(done(n.a)!); return { v: a, calc: '', why: { k: 'minus' } }; } if (n.t !== 'o') throw new Stop('unclear');
  const a = done(n.a)!, b = done(n.b)!, fr = !point && (a.d > 1 || b.d > 1);
  if (n.o === '^') { const v = pow(a, b), k = Math.abs(b.n); return { v, calc: b.n >= 2 && k <= 5 ? `${Array.from({ length: k }, () => P(a)).join(' × ')} = ${T(v)}` : `${P(a)}^${T(b)} = ${T(v)}`, why: { k: b.n < 0 ? 'power_minus' : 'power', v: { n: String(k) } } }; }
  if (n.o === '*' || n.o === 'of') { const v = mul(a, b); return { v, calc: `${T(a)} × ${P(b)} = ${fr && (a.n * b.n !== v.n || a.d * b.d !== v.d) ? `${T({ n: a.n * b.n, d: a.d * b.d })} = ` : ''}${T(v)}`, why: { k: n.o === 'of' ? 'of' : fr ? 'times_fr' : 'times' } }; }
  if (n.o === '/') { if (!b.n) throw new Stop('zero'); const v = div(a, b); if (fr) { const flip = num(b.d, b.n), raw = { n: a.n * flip.n, d: a.d * flip.d }; return { v, calc: `${T(a)} ÷ ${P(b)} = ${T(a)} × ${P(flip)} = ${raw.n !== v.n || raw.d !== v.d ? `${raw.d === 1 ? T(raw) : `${minus(String(raw.n))}/${raw.d}`} = ` : ''}${T(v)}`, why: { k: 'divide_fr' } }; } return { v, calc: `${T(a)} ÷ ${P(b)} = ${T(v)}`, why: { k: 'divide' } }; }
  const plus = n.o === '+', v = plus ? add(a, b) : sub(a, b), sign = plus ? '+' : '−'; if (fr && a.d !== b.d) { const l = lcm(a.d, b.d), x = a.n * l / a.d, y = b.n * l / b.d, r = plus ? x + y : x - y; return { v, calc: `${T(a)} ${sign} ${P(b)} = ${minus(String(x))}/${l} ${sign} ${y < 0 ? `(${minus(String(y))}/${l})` : `${y}/${l}`} = ${v.d === l ? '' : `${minus(String(r))}/${l} = `}${T(v)}`, why: { k: 'same_bottom', v: { n: String(l) } } }; }
  return { v, calc: `${T(a)} ${sign} ${P(b)} = ${T(v)}`, why: { k: fr ? 'tops' : plus ? (a.n < 0 || b.n < 0 ? 'signs' : 'plus') : a.n < 0 || b.n < 0 ? 'signs' : 'take' } };
}
const copy = (n: Node): Node => (n.t === 'n' || n.t === 'v' ? { ...n } : n.t === 'o' ? { ...n, a: copy(n.a), b: copy(n.b) } : { ...n, a: copy(n.a) } as Node);
export function value(n: Node): Num { let x = copy(n); for (;;) { const v = done(x); if (v) return v; const l: Spot[] = []; spots(x, 0, y => { x = y; }, l); if (!l.length) throw new Stop('hard'); l[0].put({ t: 'n', v: little(l[0].n).v }); } }
function sums(n0: Node): { steps: Step[]; v: Num } {
  let n = copy(n0); const steps: Step[] = [];
  for (let i = 0; i < 40; i++) {
    const v = done(n); if (v) return { steps, v }; const l: Spot[] = []; spots(n, 0, x => { n = x; }, l); if (!l.length) throw new Stop('hard'); const s = l.reduce((a, b) => (b.deep > a.deep || (b.deep === a.deep && b.prec > a.prec) ? b : a)), x = little(s.n), first = s.deep > 0 && s.n !== n;
    s.put({ t: 'n', v: x.v }); if (!x.calc) continue; steps.push({ show: show(n), calc: x.calc, why: first ? { ...x.why, v: { ...x.why.v, first: '1' } } : x.why });
  } throw new Stop('hard');
}

// ---------------------------------------------------------------- letters: x, 3x², 2x + 3y
type Poly = Record<string, Num>;      // '' is the plain number, 'x' the x, 'xx' the x²
const put = (p: Poly, k: string, v: Num): Poly => { const s = p[k] ? add(p[k], v) : v; if (s.n) p[k] = s; else delete p[k]; return p; };
const join = (a: Poly, b: Poly, s: Num = ONE): Poly => { const o = { ...a }; for (const k in b) put(o, k, mul(b[k], s)); return o; }, scale = (a: Poly, s: Num): Poly => join({}, a, s);
function poly(n: Node): Poly {
  if (n.t === 'n') return put({}, '', n.v); if (n.t === 'v') return { [n.s]: ONE }; if (n.t === '-') return scale(poly(n.a), num(-1)); if (!vars(n).size) return put({}, '', value(n)); if (n.t === '%') return scale(poly(n.a), num(1, 100)); if (n.t !== 'o') throw new Stop('hard');
  const a = poly(n.a), b = poly(n.b), plainB = Object.keys(b).every(k => k === ''); if (n.o === '+') return join(a, b); if (n.o === '-') return join(a, b, num(-1));
  if (n.o === '/') { if (!plainB) throw new Stop('hard'); return scale(a, div(ONE, b[''] ?? ZERO)); } if (n.o === '^') { const e = b['']; if (!plainB || (e && (e.d !== 1 || e.n < 0 || e.n > 2))) throw new Stop('hard'); return !e ? { '': ONE } : e.n === 1 ? a : times(a, a); } return times(a, b);
}
function times(a: Poly, b: Poly): Poly { const o: Poly = {}; for (const i in a) for (const j in b) { const k = [...i, ...j].sort().join(''); if (k.length > 2) throw new Stop('hard'); put(o, k, mul(a[i], b[j])); } return o; }
const name = (k: string) => (k.length === 2 && k[0] === k[1] ? `${k[0]}²` : k);
/** 3x² − 5x + 2 */
export function line(p: Poly): string {
  const ks = Object.keys(p).sort((a, b) => b.length - a.length || (a < b ? -1 : 1)); if (!ks.length) return '0';
  return ks.map((k, i) => { const v = p[k], a = { n: Math.abs(v.n), d: v.d }, c = k && is(a, 1) ? '' : k && a.d > 1 && !(point && ends(a)) ? `(${T(a)})` : T(a); return `${i ? (v.n < 0 ? ' − ' : ' + ') : v.n < 0 ? '−' : ''}${c}${name(k)}`; }).join('');
}
const bottoms = (...ps: Poly[]) => ps.flatMap(p => Object.values(p)).reduce((l, v) => lcm(l, v.d), 1);
const at = (p: Poly, s: string, v: Num): Num => Object.keys(p).reduce((a, k) => add(a, [...k].reduce((x, c) => (c === s ? mul(x, v) : x), p[k])), ZERO);
/** A bracket with a letter in it has to be opened. */
const opens = (n: Node): boolean => (n.t === 'n' || n.t === 'v' ? false : n.t === 'o' ? (!!n.par && vars(n).size > 0 && n.o !== '/') || opens(n.a) || opens(n.b) : (n.t === '-' && !!n.par && vars(n).size > 0) || opens(n.a));
type Eq = { a: Node; b: Node };
const eqText = (e: Eq) => `${show(e.a)} = ${show(e.b)}`, both = (l: Poly, r: Poly) => `${line(l)} = ${line(r)}`;
/** The first lines of every equation: no brackets, the same kinds together, no fractions. */
function ready(e: Eq, steps: Step[]): [Poly, Poly] {
  let l = poly(e.a), r = poly(e.b); const was = eqText(e), now = both(l, r), inside = [e.a, e.b].some(opens); if (now !== was && (inside || bottoms(l, r) === 1)) steps.push({ show: now, why: { k: inside ? 'open' : 'collect' } });
  const m = bottoms(l, r); if (m > 1) { l = scale(l, num(m)); r = scale(r, num(m)); const s = both(l, r); if (s !== now) steps.push({ show: s, why: { k: 'clear', v: { n: String(m) } } }); } return [l, r];
}
function straight(l: Poly, r: Poly, s: string, steps: Step[]): Num | 'none' | 'any' {
  if ((l[s] ?? ZERO).n / (l[s]?.d ?? 1) < (r[s] ?? ZERO).n / (r[s]?.d ?? 1)) { [l, r] = [r, l]; steps.push({ show: both(l, r), why: { k: 'turn' } }); }
  const away = (k: string) => { const v = r[k] && k ? r[k] : k ? undefined : l['']; if (!v) return; const t = line({ [k]: { n: Math.abs(v.n), d: v.d } }); l = join(l, { [k]: v }, num(-1)); r = join(r, { [k]: v }, num(-1)); steps.push({ show: both(l, r), why: { k: v.n > 0 ? 'take_both' : 'add_both', v: { t } } }); }; away(s); away('');
  const c = l[s], v = r[''] ?? ZERO; if (!c) return v.n ? 'none' : 'any'; const x = div(v, c); if (!is(c, 1)) steps.push({ show: `${s} = ${T(x)}`, calc: is(c, -1) ? undefined : `${T(v)} ÷ ${P(c)} = ${T(x)}`, why: { k: is(c, -1) ? 'change_sign' : 'divide_both', v: { n: T(c) } } }); return x;
}
/** Both sides worked out with the answer put in. */
const proof = (e: Eq, vs: { s: string; v: Num }[]) => { const fill = (n: Node): Node => (n.t === 'v' ? { t: 'n', v: vs.find(x => x.s === n.s)?.v ?? ZERO } : n.t === 'n' ? n : n.t === 'o' ? { ...n, near: false, a: fill(n.a), b: fill(n.b) } : { ...n, a: fill(n.a) } as Node); const a = fill(e.a), b = fill(e.b), x = value(a), y = value(b); if (x.n !== y.n || x.d !== y.d) throw new Stop('hard'); return `${show(a)} = ${T(x)}${b.t === 'n' ? '' : `,  ${show(b)} = ${T(y)}`}`; };
const about = (a: Num) => (a.d > 1 && !point ? `${ends(a) ? '=' : '≈'} ${ends(a) ? dec(a) : minus((a.n / a.d).toFixed(2))}` : undefined), mixed = (a: Num) => (a.d > 1 && Math.abs(a.n) > a.d && !point ? `= ${a.n < 0 ? '−' : ''}${Math.floor(Math.abs(a.n) / a.d)} ${Math.abs(a.n) % a.d}/${a.d}` : undefined);

function square(e: Eq, s: string, l: Poly, r: Poly, steps: Step[], ask: string): Solved {
  let p = join(l, r, num(-1)); const g = Object.values(p).reduce((a, v) => gcd(a, v.n), 0) || 1, sign = (p[s + s]?.n ?? 1) < 0 ? -1 : 1; if (Object.keys(r).length) steps.push({ show: `${line(p)} = 0`, why: { k: 'zero_right' } }); if (g * sign !== 1) { p = scale(p, num(sign, g)); steps.push({ show: `${line(p)} = 0`, why: { k: 'smaller', v: { n: minus(String(g * sign)) } } }); }
  const a = p[s + s].n, b = p[s]?.n ?? 0, c = p['']?.n ?? 0, out = (vs: Num[]): Solved => { const u = vs.filter((v, i) => !vs.slice(0, i).some(w => w.n === v.n && w.d === v.d)); return { kind: 'square', ask, steps, answer: u.map(v => `${s} = ${T(v)}`).join('  or  '), check: proof(e, [{ s, v: u[0] }]), end: 'one', values: u.map(v => ({ s, v: v.n / v.d })) }; }, none = (): Solved => ({ kind: 'square', ask, steps, answer: '', end: 'none', values: [] });
  if (!b) { const v = num(-c, a); if (c) steps.push({ show: `${s}² = ${T(v)}`, why: { k: 'alone' } }); if (v.n < 0) { steps.push({ show: `${s}² = ${T(v)}`, why: { k: 'no_root' } }); return none(); } const x = root(v.n), y = root(v.d); if (x !== null && y !== null) { const z = num(x, y); steps.push({ show: x ? `${s} = ${T(z)}  or  ${s} = ${T(neg(z))}` : `${s} = 0`, why: { k: 'two_roots', v: { a: T(z), b: T(v) } } }); return out(x ? [z, neg(z)] : [ZERO]); } return formula(); }
  if (!c) { const g2 = gcd(a, b), f = { [s]: num(a / g2), '': num(b / g2) }; steps.push({ show: `${g2 === 1 ? '' : g2}${s}(${line(f)}) = 0`, why: { k: 'common', v: { t: `${g2 === 1 ? '' : g2}${s}` } } }); steps.push({ show: `${s} = 0  or  ${line(f)} = 0`, why: { k: 'one_is_zero' } }); return out([ZERO, num(-b, a)]); }
  const D = b * b - 4 * a * c; if (!Number.isSafeInteger(D)) throw new Stop('big'); const q = root(D); if (D >= 0 && q !== null) {
    const m = (b + q) / 2, k = (b - q) / 2, g1 = gcd(a, m), x1 = a / g1, x0 = m / g1, g2 = k / x1; if (!Number.isInteger(g2)) return formula(); steps.push({ show: `${a === 1 ? '' : a}${s}² ${m < 0 ? '−' : '+'} ${Math.abs(m) === 1 ? '' : Math.abs(m)}${s} ${k < 0 ? '−' : '+'} ${Math.abs(k) === 1 ? '' : Math.abs(k)}${s} ${c < 0 ? '−' : '+'} ${Math.abs(c)} = 0`, calc: `${minus(String(m))} + ${k < 0 ? `(${minus(String(k))})` : k} = ${minus(String(b))},  ${minus(String(m))} × ${k < 0 ? `(${minus(String(k))})` : k} = ${minus(String(a * c))}`, why: { k: 'split', v: { a: minus(String(m)), b: minus(String(k)), c: minus(String(b)), d: minus(String(a * c)) } } });
    const f1 = { [s]: num(x1), '': num(x0) }, f2 = { [s]: num(g1), '': num(g2) }; steps.push({ show: line(f1) === line(f2) ? `(${line(f1)})² = 0` : `(${line(f1)})(${line(f2)}) = 0`, why: { k: 'brackets' } }); if (line(f1) !== line(f2)) steps.push({ show: `${line(f1)} = 0  or  ${line(f2)} = 0`, why: { k: 'one_is_zero' } }); return out([num(-x0, x1), num(-g2, g1)]); }
  return formula();
  function formula(): Solved {
    const D2 = b * b - 4 * a * c; steps.push({ show: `${b < 0 ? `(${minus(String(b))})` : b}² − 4 × ${a} × ${c < 0 ? `(${minus(String(c))})` : c} = ${minus(String(D2))}`, why: { k: 'under_root' } }); if (D2 < 0) { steps.push({ show: `√(${minus(String(D2))})`, why: { k: 'no_root' } }); return none(); }
    steps.push({ show: `${s} = (${minus(String(-b))} ± √${D2}) / ${2 * a}`, why: { k: 'formula' } }); let m = 1, rest = D2; for (let i = 2; i * i <= rest; i++) while (rest % (i * i) === 0) { rest /= i * i; m *= i; } const k = gcd(gcd(b, m), 2 * a) || 1, B = -b / k, M = m / k, A = 2 * a / k, top = `${B ? `${minus(String(B))} ± ` : '±'}${M === 1 ? '' : M}√${rest}`; const answer = `${s} = ${A === 1 ? top : `(${top}) / ${A}`}`; if (m > 1 || k > 1) steps.push({ show: answer, why: { k: 'shorter' } });
    const v = [(-b + Math.sqrt(D2)) / (2 * a), (-b - Math.sqrt(D2)) / (2 * a)]; return { kind: 'square', ask, steps, answer, about: `≈ ${v.map(x => minus(x.toFixed(2))).join('  or  ')}`, end: 'one', values: v.map(x => ({ s, v: x })) };
  }
}
function two(es: [Eq, Eq], s: [string, string], ask: string): Solved {
  const steps: Step[] = [], [x, y] = s; const row = (e: Eq): { x: number; y: number; c: number } => { const l = poly(e.a), r = poly(e.b); if ([l, r].some(p => Object.keys(p).some(k => k.length > 1))) throw new Stop('hard'); let p = join(l, r, num(-1)); p = scale(p, num(bottoms(p))); const g = Object.values(p).reduce((a, v) => gcd(a, v.n), 0) || 1; return { x: (p[x]?.n ?? 0) / g, y: (p[y]?.n ?? 0) / g, c: -(p['']?.n ?? 0) / g || 0 }; };
  type Row = ReturnType<typeof row>; const w = (r: Row) => both(join(put({}, x, num(r.x)), put({}, y, num(r.y))), put({}, '', num(r.c))); const A = row(es[0]), B = row(es[1]); if (w(A) !== eqText(es[0]) || w(B) !== eqText(es[1])) steps.push({ show: `${w(A)}\n${w(B)}`, why: { k: 'same_order' } });
  const end = (e: 'none' | 'any'): Solved => ({ kind: 'two', ask, steps, answer: '', end: e, values: [] }); if (A.x * B.y === A.y * B.x) { steps.push({ show: `${w(A)}\n${w(B)}`, why: { k: A.x * B.c === B.x * A.c && A.y * B.c === B.y * A.c ? 'same_line' : 'never_meet' } }); return end(A.x * B.c === B.x * A.c && A.y * B.c === B.y * A.c ? 'any' : 'none'); }
  // one letter goes: the one that needs the smaller numbers
  const cost = (a: number, b: number) => (a && b ? lcm(a, b) : 0), dropX = cost(A.x, B.x) <= cost(A.y, B.y), gone: 'x' | 'y' = dropX ? 'x' : 'y', stay: 'x' | 'y' = dropX ? 'y' : 'x', ga = A[gone], gb = B[gone]; let one: Row;
  if (!ga || !gb) one = ga ? B : A; else { const l = lcm(ga, gb), ma = l / Math.abs(ga), mb = l / Math.abs(gb), a2 = { x: A.x * ma, y: A.y * ma, c: A.c * ma }, b2 = { x: B.x * mb, y: B.y * mb, c: B.c * mb }; if (ma > 1 || mb > 1) steps.push({ show: `${w(a2)}\n${w(b2)}`, why: { k: ma > 1 && mb > 1 ? 'make_same_two' : 'make_same', v: { a: String(ma > 1 ? ma : mb), b: String(mb), t: dropX ? x : y, n: ma > 1 ? '1' : '2' } } });
    const minusIt = ga > 0 === gb > 0; one = minusIt ? { x: a2.x - b2.x, y: a2.y - b2.y, c: a2.c - b2.c } : { x: a2.x + b2.x, y: a2.y + b2.y, c: a2.c + b2.c }; steps.push({ show: w(one), why: { k: minusIt ? 'subtract_rows' : 'add_rows', v: { t: dropX ? x : y } } }); }
  const S = dropX ? y : x, G = dropX ? x : y, vs = num(one.c, one[stay]); if (one[stay] !== 1) steps.push({ show: `${S} = ${T(vs)}`, why: { k: one[stay] === -1 ? 'change_sign' : 'divide_both', v: { n: minus(String(one[stay])) } } });
  const use = ga && (!gb || Math.abs(ga) <= Math.abs(gb)) ? A : B, rest = sub(num(use.c), mul(num(use[stay]), vs)), vg = div(rest, num(use[gone])), into = join(put({}, G, num(use[gone])), put({}, '', mul(num(use[stay]), vs))); if (use[stay]) steps.push({ show: both(into, put({}, '', num(use.c))), why: { k: 'put_in', v: { t: `${S} = ${T(vs)}`, n: use === A ? '1' : '2' } } });
  steps.push({ show: `${G} = ${T(vg)}`, why: { k: 'then' } }); const v = [{ s: x, v: dropX ? vg : vs }, { s: y, v: dropX ? vs : vg }]; return { kind: 'two', ask, steps, answer: v.map(q => `${q.s} = ${T(q.v)}`).join(',  '), check: es.map(e => proof(e, v)).join('\n'), end: 'one', values: v.map(q => ({ s: q.s, v: q.v.n / q.v.d })) };
}

// ---------------------------------------------------------------- factors
const primes = (n: number): [number, number][] => { const o: [number, number][] = []; for (let p = 2; p * p <= n; p++) { let k = 0; while (n % p === 0) { n /= p; k++; } if (k) o.push([p, k]); } if (n > 1) o.push([n, 1]); return o; };
const written = (f: [number, number][]) => (f.length ? f.flatMap(([p, k]) => Array(k).fill(p)).join(' × ') : '1');
const ASKS: [RegExp, 'lcm' | 'hcf' | 'primes'][] = [[/\bl\.?\s*c\.?\s*m\b\.?|lowest common multiple|least common multiple|மீ\.?\s*(?:சி|பொ)\.?\s*ம|लघुत्तम|ल\.\s*स/i, 'lcm'], [/\bh\.?\s*c\.?\s*f\b\.?|\bg\.?\s*c\.?\s*d\b\.?|highest common factor|greatest common (?:factor|divisor)|மீ\.?\s*(?:பெ|பொ)\.?\s*(?:வ|கா)|महत्तम|म\.\s*स/i, 'hcf'], [/prime factor|factori[sz]e|பகா|अभाज्य/i, 'primes']];
function factors(s: string, want: 'lcm' | 'hcf' | 'primes', ask: string): Solved {
  const ns = (plain(s).match(/\d+/g) ?? []).map(Number).filter(n => n > 0); if (ns.length < (want === 'primes' ? 1 : 2) || ns.length > 5) throw new Stop('unclear'); if (ns.some(n => n > 1e9)) throw new Stop('big'); const f = ns.map(primes), steps: Step[] = ns.map((n, i) => ({ show: `${n} = ${written(f[i])}`, why: { k: i ? 'primes_too' : 'primes' } }));
  if (want === 'primes') return { kind: 'factors', ask, steps, answer: `${ns[0]} = ${written(f[0])}`, end: 'one', values: [{ s: '', v: ns[0] }] }; const all = [...new Set(f.flatMap(x => x.map(y => y[0])))].sort((a, b) => a - b), use = all.map(p => [p, (want === 'lcm' ? Math.max : Math.min)(...f.map(x => x.find(y => y[0] === p)?.[1] ?? 0))] as [number, number]).filter(x => x[1]), v = use.reduce((a, [p, k]) => a * p ** k, 1); if (!Number.isSafeInteger(v)) throw new Stop('big');
  steps.push({ show: use.reduce((a, x) => a + x[1], 0) > 1 ? `${written(use)} = ${v}` : String(v), why: { k: use.length ? (want === 'lcm' ? 'most_of_each' : 'in_all') : 'none_shared' } }); return { kind: 'factors', ask, steps, answer: `${want === 'lcm' ? 'LCM' : 'HCF'} = ${v}`, end: 'one', values: [{ s: '', v }], check: ns.map(n => (want === 'lcm' ? `${v} ÷ ${n} = ${v / n}` : `${n} ÷ ${v} = ${n / v}`)).join(',  ') };
}

/** The whole problem worked out, or the reason why not. */
export function solve(raw: string, upTo = 12): Solved | { fault: Fault; from?: number } {
  point = false; const s0 = raw.trim(); if (!s0) return { fault: 'empty' }; if (s0.length > 160) return { fault: 'hard' };
  try {
    const f = ASKS.find(([re]) => re.test(s0)), out = f ? factors(s0, f[1], s0) : work(clean(s0).replace(/^(?:solve|find|what is|simplify|evaluate|calculate)\s*:?\s*/, '').replace(/[?.]$/, '')); if (!out.steps.length && out.end === 'one' && out.kind === 'sum') return { fault: 'unclear' };
    return CLASS[out.kind] > upTo ? { fault: 'class', from: CLASS[out.kind] } : out;
  } catch (e) { return { fault: e instanceof Stop ? e.code : 'hard' }; }
}
function work(s: string): Solved {
  const list = s.split(/\s*(?:[;,\n&]|\band\b)\s*/).filter(Boolean), eqs = list.map(x => { const h = x.split('='); if (h.length > 2 || h.some(y => !y.trim())) throw new Stop('unclear'); return h; });
  if (eqs.length === 1 && eqs[0].length === 1) { const n = read(list[0]); if (vars(n).size) { const p = poly(n), t = line(p), ask = show(n); if (t === ask) throw new Stop('unclear'); return { kind: 'line', ask, steps: [{ show: t, why: { k: opens(n) ? 'open' : 'collect' } }], answer: t, end: 'one', values: [] }; } const { steps, v } = sums(n); return { kind: 'sum', ask: show(n), steps, answer: T(v), about: mixed(v) ?? about(v), end: 'one', values: [{ s: '', v: v.n / v.d }] }; }
  if (eqs.some(h => h.length !== 2)) throw new Stop('unclear'); const es = eqs.map(([a, b]) => ({ a: read(a), b: read(b) })), vs = [...new Set(es.flatMap(e => [...vars(e.a), ...vars(e.b)]))].sort(), ask = es.map(eqText).join('\n');
  if (es.length === 2 && vs.length === 2) return two(es as [Eq, Eq], vs as [string, string], ask); if (es.length !== 1 || vs.length !== 1) throw new Stop(vs.length ? 'hard' : 'unclear');
  const steps: Step[] = [], [l, r] = ready(es[0], steps), x = vs[0]; const left = join(l, r, num(-1)); if (left[x + x]) return square(es[0], x, l, r, steps, ask);
  if (l[x + x]) { const q = l[x + x]; delete l[x + x]; delete r[x + x]; steps.push({ show: both(l, r), why: { k: 'take_both', v: { t: line({ [x + x]: q }) } } }); }
  const v = straight(l, r, x, steps); if (v === 'none' || v === 'any') return { kind: 'line', ask, steps, answer: '', end: v, values: [] }; return { kind: 'line', ask, steps, answer: `${x} = ${T(v)}`, about: mixed(v) ?? about(v), check: proof(es[0], [{ s: x, v }]), end: 'one', values: [{ s: x, v: v.n / v.d }] };
}
/** Is this the right answer? "x = 5", "5", "5/2", "2.5" and "2 1/2" all count; two answers in any order. */
export function right(s: Solved, typed: string): boolean {
  const t = typed.trim(); if (!t) return false; if (s.end !== 'one') return s.end === 'none' ? /\b(no|none|not)\b|இல்லை|नहीं/i.test(t) : /\b(any|all|every|many)\b|எல்லா|सभी/i.test(t); if (!s.values.length) return clean(t).replace(/[\s*]/g, '') === clean(s.answer).replace(/[\s*]/g, '');
  const near = (a: number, b: number) => Math.abs(a - b) <= Math.max(0.006, Math.abs(b) * 1e-6), keep = point, got: { s: string; v: number }[] = []; try { for (const x of clean(t).replace(/(\.\d{9})\d+/g, '$1').split(/\s*(?:[;,\n&]|\band\b|\bor\b)\s*/).filter(Boolean)) { const m = /^(?:([a-z]|lcm|hcf|gcd)\s*=)?\s*(.+)$/.exec(x); if (!m) return false; const v = value(read(m[2])); got.push({ s: m[1] && m[1].length === 1 ? m[1] : '', v: v.n / v.d }); } } catch { return false; } finally { point = keep; }
  if (s.kind === 'two') return got.length === 2 && s.values.every((w, i) => got.some((g, j) => near(g.v, w.v) && (g.s ? g.s === w.s : i === j))); return got.length === s.values.length && s.values.every(w => got.some(g => near(g.v, w.v))) && got.every(g => s.values.some(w => near(g.v, w.v)));
}
/** A problem of the same kind with other numbers and an answer that is as easy to write: for practising. Null when none is found. */
export function another(raw: string, rnd: () => number, upTo = 12): string | null {
  const a = solve(raw, upTo); if ('fault' in a || a.end !== 'one') return null; const whole = a.values.every(v => Number.isInteger(v.v)), ask = a.ask;
  for (let i = 0; i < 500; i++) {
    const q = ask.replace(/\d+/g, d => { const top = 10 ** Math.min(3, d.length), low = d.length > 1 ? top / 10 : +d < 2 ? 0 : 2; return d.length > 3 ? String(+d + Math.floor((rnd() - 0.5) * +d * 0.4)) : String(Math.max(d === '0' ? 0 : 1, Math.floor(low + rnd() * (top - low)))); }); if (q === ask) continue;
    const b = solve(q, upTo); if ('fault' in b || b.end !== 'one' || b.kind !== a.kind || Math.abs(b.steps.length - a.steps.length) > 1 || b.answer.length > a.answer.length + 2 || b.answer === a.answer) continue; if (whole && !b.values.every(v => Number.isInteger(v.v))) continue; if (a.steps[0] && b.steps[0] && a.steps[0].why.k !== b.steps[0].why.k) continue; return b.ask;
  } return null;
}
