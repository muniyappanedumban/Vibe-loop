// The twelve patterns of the 3D story (owner's yes 16 Dec 2026). Each is drawn once by the small pen below into lines from 0 to 1, so the same
// lines become a picture for the 3D floor (patternMask) and a small drawing on the page (patternPath). Our own drawings: nothing is copied.
export type Line = { w: number; p: [number, number][]; fill?: boolean };
const TAU = Math.PI * 2, P = Math.PI;
class Pen { out: Line[] = []; cur: [number, number][][] = []; m = [1, 0, 0, 1, 0, 0]; kept: number[][] = []; w = 0.01;
  at(x: number, y: number): [number, number] { const m = this.m; return [m[0] * x + m[2] * y + m[4], m[1] * x + m[3] * y + m[5]]; }
  begin() { this.cur = []; } to(x: number, y: number) { const a = this.at(x, y); if (!this.cur.length) this.cur.push([a]); else this.cur[this.cur.length - 1].push(a); } move(x: number, y: number) { this.cur.push([this.at(x, y)]); }
  oval(x: number, y: number, a: number, b: number, turn = 0, from = 0, to = TAU) { for (let i = 0; i <= 28; i++) { const t = from + (to - from) * i / 28, c = Math.cos(t) * a, s = Math.sin(t) * b, q: [number, number] = [x + c * Math.cos(turn) - s * Math.sin(turn), y + c * Math.sin(turn) + s * Math.cos(turn)]; if (i) this.to(...q); else this.move(...q); } }
  bend(x0: number, y0: number, cx: number, cy: number, x: number, y: number) { for (let i = 1; i <= 10; i++) { const t = i / 10, k = 1 - t; this.to(k * k * x0 + 2 * k * t * cx + t * t * x, k * k * y0 + 2 * k * t * cy + t * t * y); } }
  curve(x0: number, y0: number, a: number, b: number, c: number, d: number, x: number, y: number) { for (let i = 1; i <= 12; i++) { const t = i / 12, k = 1 - t; this.to(k * k * k * x0 + 3 * k * k * t * a + 3 * k * t * t * c + t * t * t * x, k * k * k * y0 + 3 * k * k * t * b + 3 * k * t * t * d + t * t * t * y); } }
  draw(fill = false) { for (const p of this.cur) if (p.length > 1) this.out.push(fill ? { w: 0.004, p, fill } : { w: this.w, p }); this.cur = []; }
  in(f: () => void, x: number, y: number, turn = 0) { const was = this.m, [e, g] = this.at(x, y), c = Math.cos(turn), s = Math.sin(turn); this.m = [was[0] * c + was[2] * s, was[1] * c + was[3] * s, -was[0] * s + was[2] * c, -was[1] * s + was[3] * c, e, g]; f(); this.m = was; } }
const grid = (n: number, f: (i: number, j: number) => void) => { for (let i = 0; i < n; i++) for (let j = 0; j < n; j++) f(i, j); };
const DRAW: Record<string, (x: Pen) => void> = {
  Kolam: x => { x.w = 0.016; grid(5, (i, j) => { if ((i + j) % 2) return; const a = 0.14 + i * 0.18, b = 0.14 + j * 0.18; x.begin(); x.oval(a, b, 0.125, 0.07, P / 4); x.oval(a, b, 0.125, 0.07, -P / 4); x.draw(); x.begin(); x.oval(a, b, 0.012, 0.012); x.draw(true); }); },
  Mandala: x => { x.w = 0.011; x.in(() => { for (const [n, r, l] of [[8, 0.05, 0.1], [12, 0.14, 0.12], [16, 0.25, 0.1], [24, 0.34, 0.1]]) for (let i = 0; i < n; i++) x.in(() => { x.begin(); x.move(0, -r); x.bend(0, -r, 0.05, -(r + l / 2), 0, -(r + l)); x.bend(0, -(r + l), -0.05, -(r + l / 2), 0, -r); x.draw(); }, 0, 0, i * TAU / n); x.begin(); x.oval(0, 0, 0.46, 0.46); x.draw(); }, 0.5, 0.5); },
  Paisley: x => { x.w = 0.012; grid(3, (i, j) => x.in(() => { for (const k of [1, 0.62, 0.3]) { x.begin(); x.move(0, -0.12 * k); x.curve(0, -0.12 * k, 0.13 * k, -0.04 * k, 0.1 * k, 0.11 * k, 0, 0.1 * k); x.curve(0, 0.1 * k, -0.1 * k, 0.1 * k, -0.07 * k, -0.03 * k, 0, -0.12 * k); x.draw(); } }, 0.2 + i * 0.3, 0.2 + j * 0.3, (i + j) % 2 ? P : 0)); },
  Lotus: x => { x.w = 0.012; grid(2, (i, j) => x.in(() => { for (const a of [-1.1, -0.7, -0.35, 0, 0.35, 0.7, 1.1]) x.in(() => { x.begin(); x.move(0, 0); x.bend(0, 0, 0.06, -0.1, 0, -0.2); x.bend(0, -0.2, -0.06, -0.1, 0, 0); x.draw(); }, 0, 0, a); }, 0.27 + i * 0.46, 0.33 + j * 0.46)); },
  Jaali: x => { x.w = 0.018; grid(5, (i, j) => { x.begin(); for (let k = 0; k <= 16; k++) { const r = k % 2 ? 0.052 : 0.1, t = k * P / 8; x.to((i + 0.5) / 5 + Math.cos(t) * r, (j + 0.5) / 5 + Math.sin(t) * r); } x.draw(); }); },
  Ikat: x => { x.w = 0.014; grid(4, (i, j) => { for (let k = 0; k < 4; k++) { const a = 0.125 + i * 0.25, b = 0.125 + j * 0.25, r = 0.11 - k * 0.026; x.begin(); x.move(a, b - r * 1.1); x.to(a + r, b); x.to(a, b + r * 1.1); x.to(a - r, b); x.to(a, b - r * 1.1); x.draw(); } }); },
  Warli: x => { x.w = 0.01; x.in(() => { for (let i = 0; i < 14; i++) x.in(() => x.in(() => { x.begin(); x.move(-0.03, -0.03); x.to(0.03, -0.03); x.to(0, 0.005); x.draw(true); x.begin(); x.move(0, 0.005); x.to(-0.025, 0.04); x.to(0.025, 0.04); x.draw(true); x.begin(); x.oval(0, -0.055, 0.016, 0.016); x.draw(true);
      x.begin(); x.move(-0.06, 0); x.to(0, -0.028); x.to(0.06, 0); x.move(-0.03, 0.085); x.to(0, 0.035); x.to(0.03, 0.085); x.draw(); }, 0, -0.34), 0, 0, i * TAU / 14); for (const r of [0.08, 0.14, 0.2]) { x.begin(); x.oval(0, 0, r, r); x.draw(); } }, 0.5, 0.5); },
  Bandhani: x => grid(9, (i, j) => { const a = 0.06 + i * 0.11, b = 0.06 + j * 0.11, r = (i + j) % 3 ? 0.018 : 0.034; x.w = 0.008; x.begin(); x.oval(a, b, r, r); x.draw(); x.begin(); x.oval(a, b, 0.007, 0.007); x.draw(true); }),
  Waves: x => { x.w = 0.012; for (let j = 0; j < 8; j++) for (let i = 0; i < 7; i++) for (const r of [0.085, 0.055, 0.026]) { x.begin(); x.oval(i * 0.17 + (j % 2) * 0.085, 0.12 + j * 0.12, r, r, 0, P, TAU); x.draw(); } },
  Temple: x => { x.w = 0.014; grid(5, (i, j) => { const a = 0.1 + i * 0.2, b = 0.19 + j * 0.19; for (let k = 0; k < 4; k++) { const w = 0.08 - k * 0.02, y = b - 0.036 * (k + 1); x.begin(); x.move(a - w, y); x.to(a + w, y); x.to(a + w, y + 0.036); x.to(a - w, y + 0.036); x.to(a - w, y); x.draw(); } }); },
  Marigold: x => { x.w = 0.009; grid(4, (i, j) => { for (const [n, r] of [[12, 0.085], [9, 0.055], [6, 0.028]]) { x.begin(); for (let k = 0; k <= n * 6; k++) { const t = k / (n * 6) * TAU, q = r + 0.012 * Math.abs(Math.sin(n * t / 2)); x.to(0.14 + i * 0.24 + Math.cos(t) * q, 0.14 + j * 0.24 + Math.sin(t) * q); } x.draw(); } }); },
  Plain: x => { x.w = 0.014; for (const r of [0.47, 0.43]) { x.begin(); x.oval(0.5, 0.5, r, r); x.draw(); } } };
export type Pattern = keyof typeof DRAW & string; export const PATTERNS: Pattern[] = Object.keys(DRAW);
export const patternLines = (n: string): Line[] => { const x = new Pen(); (DRAW[n] ?? DRAW.Plain)(x); return x.out; };
/** For a small drawing on the page: one path on a square of `s`. */
export const patternPath = (n: string, s: number): string => patternLines(n).map(l => l.p.map((q, i) => `${i ? 'L' : 'M'}${(q[0] * s).toFixed(1)} ${(q[1] * s).toFixed(1)}`).join('')).join('');
/** One byte for each point of a square picture: 255 on a line, 0 beside it, with soft edges. */
export function patternMask(n: string, s = 256): Uint8Array { const o = new Uint8Array(s * s);
  const set = (x: number, y: number, v: number) => { const k = y * s + x, b = Math.round(Math.max(0, Math.min(1, v)) * 255); if (b > o[k]) o[k] = b; };
  for (const l of patternLines(n)) { const h = Math.max(0.6, l.w * s / 2);
    if (l.fill) { const Q = l.p.map(q => [q[0] * s, q[1] * s]); const y0 = Math.max(0, Math.floor(Math.min(...Q.map(q => q[1])))), y1 = Math.min(s - 1, Math.ceil(Math.max(...Q.map(q => q[1]))));
      for (let y = y0; y <= y1; y++) { const X: number[] = []; for (let i = 0, j = Q.length - 1; i < Q.length; j = i++) if ((Q[i][1] > y) !== (Q[j][1] > y)) X.push((Q[j][0] - Q[i][0]) * (y - Q[i][1]) / (Q[j][1] - Q[i][1]) + Q[i][0]); X.sort((a, b) => a - b); for (let i = 0; i + 1 < X.length; i += 2) for (let x = Math.max(0, Math.round(X[i])); x <= Math.min(s - 1, Math.round(X[i + 1])); x++) set(x, y, 1); } }
    for (let i = 1; i < l.p.length; i++) { const ax = l.p[i - 1][0] * s, ay = l.p[i - 1][1] * s, dx = l.p[i][0] * s - ax, dy = l.p[i][1] * s - ay, d = dx * dx + dy * dy || 1;
      for (let y = Math.max(0, Math.floor(Math.min(ay, ay + dy) - h - 1)); y <= Math.min(s - 1, Math.ceil(Math.max(ay, ay + dy) + h + 1)); y++) for (let x = Math.max(0, Math.floor(Math.min(ax, ax + dx) - h - 1)); x <= Math.min(s - 1, Math.ceil(Math.max(ax, ax + dx) + h + 1)); x++) {
        const t = Math.max(0, Math.min(1, ((x - ax) * dx + (y - ay) * dy) / d)); set(x, y, h + 0.5 - Math.hypot(x - ax - dx * t, y - ay - dy * t)); } } }
  return o; }
