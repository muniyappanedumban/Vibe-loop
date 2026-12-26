// Tries one answer with its own example, with the ends of every box, with strange texts and with 25 mixed inputs, and says what is wrong with it.
// The tests use it, and so does "Try them all" in the admin panel. The app itself never loads this file.
import type { Ans, Handy, Inp } from './base';

const ODD = ['', '   ', 'a', '0', 'a,b,c', '; ; ;', 'x 5, y 0, z -3', '1,2,3', 'constructor 3, __proto__ 4', '9999999999999999999', '<b>"&', 'a>b, b>a', '10-9', '25:99', ',,,5', 'remind me of 5 x 3 today', 'word '.repeat(300)];
const near = (i: Inp, x: number) => Math.min(i.max!, Math.max(i.min!, Math.round(x / (i.step || 1)) * (i.step || 1)));
const tries = (i: Inp): unknown[] => (i.type === 'n' ? [i.min!, i.max!, near(i, i.min! + (i.max! - i.min!) / 3), near(i, i.min! + (i.max! - i.min!) * 0.8)] : i.type === 'c' ? i.opts! : i.type === 'col' ? ['#000000', '#ffffff', 'zzz', ''] : ODD);

export function wrong(o: Ans): string {
  if (!o || !o.big) return 'no answer';
  const s = JSON.stringify(o); if (/NaN|undefined|Infinity|\[object|null/.test(s)) return 'broken words: ' + s.slice(0, 160);
  const b = (o.b ?? []).find(x => !(x[1] >= 0 && x[1] <= 1.0001)); return b ? 'a bar outside its frame: ' + JSON.stringify(b) : '';
}
export function faults(x: Handy): { runs: number; bad: string[]; still: string[] } {
  const bad: string[] = [], still: string[] = []; let runs = 0, seed = 7; const R = () => (seed = (seed * 16807) % 2147483647) / 2147483647;
  const start = Object.fromEntries(x.ins.map(i => [i.k, i.def]));
  const go = (v: Record<string, unknown>, tag: string) => { runs++; try { const o = x.f(v), w = wrong(o); if (w) bad.push(`${tag}: ${w}`); return JSON.stringify(o); } catch (e) { bad.push(`${tag}: stopped, ${(e as Error).message}`); return ''; } };
  const base = go(start, 'example');
  for (const i of x.ins) { let moved = false; for (const q of tries(i)) { const r = go({ ...start, [i.k]: q }, `${i.label} = ${String(q).slice(0, 30)}`); if (r && r !== base) moved = true; } if (!moved) still.push(i.label); }
  for (let j = 0; j < 25; j++) {
    const v: Record<string, unknown> = {};
    for (const i of x.ins) v[i.k] = i.type === 'n' ? near(i, i.min! + R() * (i.max! - i.min!)) : i.type === 'c' ? i.opts![(R() * i.opts!.length) | 0] : i.type === 'col' ? '#' + ((R() * 16777215) | 0).toString(16).padStart(6, '0') : R() < 0.5 ? i.def : ODD[(R() * ODD.length) | 0];
    go(v, 'mixed ' + (j + 1));
  }
  return { runs, bad, still };
}
