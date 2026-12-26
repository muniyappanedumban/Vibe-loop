// Sound alerts (features.soundAlert, OFF; owner yes 26 Dec 2026): for people who do not hear well. The phone listens for a door bell, a cooker whistle, a crying baby, a horn, a knock or a smoke alarm
// and shows it big. Each piece of sound becomes a few numbers and is forgotten at once: nothing is kept or sent (hear.ts). It can miss a sound, and the page says so. Pure (test/engines26h.test.ts).
import { HEAR_RATE, loud, pitch, strengths } from './hear';

export const ALERTS = ['smoke', 'baby', 'bell', 'knock', 'cooker', 'horn', 'loud', 'own'] as const;
export type Alert = typeof ALERTS[number];
export const SIZE = 1024, HOP = 512, STEP_MS = HOP / HEAR_RATE * 1000;
const BIN = HEAR_RATE / SIZE, bin = (hz: number) => Math.round(hz / BIN);
/** Twenty bands, each about as wide as the ear hears them. */
const EDGE = Array.from({ length: 21 }, (_, i) => bin(120 * (7600 / 120) ** (i / 20)));
type Piece = { t: number; db: number; over: number; peak: number; share: number; high: number; mid: number; bands: Float32Array; same: number; f: number | null; v: number };
const sum = (s: Float32Array, a: number, b: number) => { let x = 0; for (let i = a; i < b; i++) x += s[i]; return x; };
const like = (a: Float32Array, b: Float32Array) => { let x = 0, y = 0, z = 0; for (let i = 0; i < a.length; i++) { x += a[i] * b[i]; y += a[i] * a[i]; z += b[i] * b[i]; } return y && z ? x / Math.sqrt(y * z) : 0; };
/** Runs of pieces for which something is true; a gap of one piece is not a gap. */
function runs(l: Piece[], is: (p: Piece) => boolean): Piece[][] { const out: Piece[][] = []; let now: Piece[] = [], miss = 0; for (const p of l) { if (is(p)) { now.push(p); miss = 0; } else if (now.length && ++miss > 1) { out.push(now); now = []; miss = 0; } } if (now.length) out.push(now); return out; }
const middle = (n: number[]) => [...n].sort((a, b) => a - b)[n.length >> 1] ?? 0;
/** How a sound goes, in 16 steps of 20 bands, without how loud it is: one's own door bell is known again by this. */
export type Print = number[];
function printOf(l: Piece[]): Print | null { if (l.length < 5) return null; const out: number[] = []; for (let i = 0; i < 16; i++) { const p = l[Math.min(l.length - 1, Math.floor(i / 16 * l.length))], logs = Array.from(p.bands, v => Math.log(v + 1e-7)); const m = logs.reduce((a, b) => a + b, 0) / 20; out.push(...logs.map(v => v - m)); } return out.map(v => Math.round(v * 100) / 100); }
export const alike = (a: Print, b: Print) => { const ma = a.reduce((x, y) => x + y, 0) / a.length, mb = b.reduce((x, y) => x + y, 0) / b.length; let x = 0, y = 0, z = 0; for (let i = 0; i < Math.min(a.length, b.length); i++) { const p = a[i] - ma, q = b[i] - mb; x += p * q; y += p * p; z += q * q; } return y && z ? x / Math.sqrt(y * z) : 0; };

export class Ear {
  private l: Piece[] = []; private floor: number[] = []; private last: Partial<Record<Alert, number>> = {}; private t = 0; private base = -60;
  want: ReadonlySet<Alert>; own: Print[];
  constructor(want: readonly Alert[], own: Print[] = []) { this.want = new Set(want); this.own = own; }
  /** One more piece of sound; the name of what it was, once, or null. */
  hear(x: Float32Array): Alert | null {
    this.t += STEP_MS; const v = loud(x), db = 20 * Math.log10(v + 1e-5); this.floor.push(db); if (this.floor.length > 300) this.floor.shift(); if (this.floor.length % 8 === 1 || this.floor.length < 20) this.base = [...this.floor].sort((a, b) => a - b)[Math.floor(this.floor.length * 0.2)];      // the room as it is: a fan that runs all night is not an alarm
    const over = db - Math.max(-62, this.base), s = strengths(x), all = sum(s, bin(80), 490) || 1e-12; let peak = bin(80); for (let i = peak; i < 490; i++) if (s[i] > s[peak]) peak = i;
    const bands = new Float32Array(20); for (let i = 0; i < 20; i++) bands[i] = sum(s, EDGE[i], Math.max(EDGE[i] + 1, EDGE[i + 1])); const was = this.l[this.l.length - 1]; const f = over > 10 && v > 0.006 ? pitch(x, 200, 900) : null;
    this.l.push({ t: this.t, db, over, peak: peak * BIN, share: sum(s, Math.max(0, peak - 2), peak + 3) / all, high: sum(s, bin(2000), 490) / all, mid: sum(s, bin(1000), bin(4000)) / all, bands, same: was ? like(was.bands, bands) : 0, f: f && f.sure > 0.72 ? f.f : null, v }); if (this.l.length > 260) this.l.shift();
    if (this.l.length < 8) return null; for (const k of ['smoke', 'own', 'bell', 'knock', 'horn', 'cooker', 'baby', 'loud'] as const) { if (!this.want.has(k) || this.t - (this.last[k] ?? -1e9) < 8000) continue; if (this.is(k)) { for (const o of ALERTS) if (o === k || this.t - (this.last[o] ?? -1e9) > 5000) this.last[o] = o === k ? this.t : Math.max(this.last[o] ?? -1e9, this.t - 5500); return k; } }
    return null;
  }
  private since(ms: number): Piece[] { const from = this.t - ms; let i = this.l.length; while (i > 0 && this.l[i - 1].t > from) i--; return this.l.slice(i); }
  /** It was quiet just before: a bell comes out of the quiet, a song on the television doesn't. */
  private alone(first: Piece, ms: number): boolean { const b = this.l.filter(p => p.t < first.t - STEP_MS && p.t > first.t - ms); return b.length >= 3 && b.filter(p => p.over < 9).length >= b.length * 0.8; }
  private is(k: Alert): boolean {
    const now = this.l[this.l.length - 1];
    if (k === 'smoke') { const r = runs(this.since(7000), p => p.over > 14 && p.peak > 2500 && p.peak < 4300 && p.share > 0.5).filter(x => x.length >= 3), f = middle(r.map(x => middle(x.map(p => p.peak)))), good = r.filter(x => Math.abs(middle(x.map(p => p.peak)) - f) < 90); return (good.length >= 4 && good.every(x => x.length <= 40)) || good.some(x => x.length >= 105); }
    if (k === 'cooker') { const r = runs(this.since(2600), p => p.over > 17 && p.high > 0.6 && p.share < 0.5); const x = r[r.length - 1]; return !!x && x.length >= 26 && x[x.length - 1] === now; }
    if (k === 'horn') { const r = runs(this.since(1600), p => p.over > 20 && p.same > 0.95 && p.mid > 0.22 && p.share < 0.62 && p.peak > 220 && p.peak < 3200 && p.high < 0.75), x = r[r.length - 1]; if (!x || x.length < 12 || x[x.length - 1] !== now) return false; const e = x.map(p => p.db); return Math.max(...e.slice(2)) - Math.min(...e.slice(2)) < 7; }
    if (k === 'baby') { const r = runs(this.since(7500), p => p.over > 12 && p.f !== null && p.f > 270 && p.f < 680).filter(x => x.length >= 10 && x.length <= 90), moves = r.filter(x => { const f = x.map(p => p.f!).sort((a, b) => a - b); return f[Math.floor(f.length * 0.9)] / f[Math.floor(f.length * 0.1)] > 1.04; }); return moves.length >= 3 && moves.reduce((a, x) => a + x.length, 0) * STEP_MS > 1700; }
    if (k === 'knock') { const l = this.since(2600), hit: Piece[] = []; l.forEach((p, i) => { const b = l[i - 2], a = l[i + 4]; if (b && a && p.over > 16 && p.db - b.db > 11 && p.db - a.db > 9 && p.high < 0.5 && !(hit.length && p.t - hit[hit.length - 1].t < 110)) hit.push(p); }); const g = hit.slice(1).map((p, i) => p.t - hit[i].t), m = middle(g); return hit.length >= 3 && hit.length <= 8 && now.t - hit[hit.length - 1].t > 380 && now.over < 9 && g.every(x => x > 110 && x < 700 && Math.abs(x - m) < m * 0.6) && this.alone(hit[0], 600); }
    if (k === 'bell') {
      const l = this.since(4200), r = runs(l, p => p.over > 13 && p.share > 0.4 && p.peak > 320 && p.peak < 2700 && p.same > 0.9).flatMap(x => { const parts: Piece[][] = []; for (const p of x) { const c = parts[parts.length - 1]; if (c && Math.abs(p.peak / middle(c.map(q => q.peak)) - 1) < 0.022) c.push(p); else parts.push([p]); } return parts; }).filter(x => x.length >= 4); if (r.length < 2) return false;
      const first = r[0], end = r[r.length - 1], hs = r.map(x => middle(x.map(p => p.peak))); return new Set(hs.map(h => Math.round(Math.log2(h) * 12))).size >= 2 && end[end.length - 1].t - first[0].t < 3600 && now.t - end[end.length - 1].t > 420 && now.over < 13 && this.alone(first[0], 600);
    }
    if (k === 'own') { if (!this.own.length) return false; const p = this.sound(); return !!p && this.own.some(o => alike(o, p) > 0.84); }
    return now.over > 34 && now.v > 0.22 && this.since(200).filter(p => p.over > 30).length >= 3;
  }
  /** The sound that has just ended, or null while it goes on or when there was none. */
  sound(): Print | null { const l = this.since(3400), i = l.findIndex(p => p.over > 13); if (i < 0) return null; let e = l.length - 1; while (e > i && l[e].over <= 11) e--; const ms = l[l.length - 1].t - l[e].t; if (ms < 260 || ms > 330 || e - i < 5) return null; return printOf(l.slice(i, Math.min(e + 1, i + 60))); }
}
/** Listens to a bell the person rings on purpose. */
export function learn(xs: Float32Array[]): Print | null { const e = new Ear([]); let p: Print | null = null; for (const x of xs) { e.hear(x); p = e.sound() ?? p; } return p; }
