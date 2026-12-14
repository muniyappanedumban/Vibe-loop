// My Day, moving: the plain rules (test/myDayMove.test.ts). Nothing here leaves the phone.
import type { MyDayEntry } from './myDayStoreCore';
export type Pt = { lat: number; lng: number; at: number; acc?: number | null };
export type Mode = 'walk' | 'jog' | 'cycle';
export type Trip = { mode: Mode; sec: number; metres: number; line: [number, number][] };
export type Done = { title: string; minutes: number; slug?: string };

const R = 6_371_000, rad = (d: number) => d * Math.PI / 180;
export function metresBetween(a: { lat: number; lng: number }, b: { lat: number; lng: number }): number {
  const x = Math.sin(rad(b.lat - a.lat) / 2) ** 2 + Math.cos(rad(a.lat)) * Math.cos(rad(b.lat)) * Math.sin(rad(b.lng - a.lng) / 2) ** 2;
  return 2 * R * Math.asin(Math.min(1, Math.sqrt(x)));
}
/** Fastest believable speed, metres a second. A faster jump is the phone losing its place, not the person. */
const TOP: Record<Mode, number> = { walk: 3.5, jog: 8, cycle: 20 };
/** The next point of a trip: kept only when the phone is sure enough (35 m), it really moved (6 m) and the speed is possible. Nothing is guessed in between. */
export function addPoint(line: Pt[], p: Pt, mode: Mode): Pt[] {
  if ((p.acc ?? 0) > 35) return line; const last = line[line.length - 1]; if (!last) return [p];
  const m = metresBetween(last, p), s = (p.at - last.at) / 1000; return m < 6 || s <= 0 || m / s > TOP[mode] ? line : [...line, p];
}
export const lengthOf = (l: { lat: number; lng: number }[]) => l.slice(1).reduce((n, p, i) => n + metresBetween(l[i], p), 0);
/** At most `n` points for the small drawing, first and last kept. */
export function thin<T>(l: T[], n = 200): T[] { return l.length <= n ? l : Array.from({ length: n }, (_, i) => l[Math.round(i * (l.length - 1) / (n - 1))]); }
/** The trip as a drawing in a box: its shape only, no map and no place names. */
export function shape(line: [number, number][], w: number, h: number, pad = 8): string {
  if (line.length < 2) return ''; const k = Math.cos(rad(line[0][0])), xs = line.map(p => p[1] * k), ys = line.map(p => -p[0]);
  const x0 = Math.min(...xs), y0 = Math.min(...ys), dx = Math.max(...xs) - x0, dy = Math.max(...ys) - y0, s = Math.min((w - 2 * pad) / (dx || 1e-9), (h - 2 * pad) / (dy || 1e-9));
  return xs.map((x, i) => `${i ? 'L' : 'M'}${(pad + (x - x0) * s + (w - 2 * pad - dx * s) / 2).toFixed(1)} ${(pad + (ys[i] - y0) * s + (h - 2 * pad - dy * s) / 2).toFixed(1)}`).join('');
}
/** Steps to metres with one ordinary step length, 70 cm: always shown as "about". */
export const stepMetres = (n: number) => Math.round(n * 0.7);
export const km = (m: number) => (m < 1000 ? `${Math.round(m)} m` : `${(m / 1000).toFixed(m < 10_000 ? 2 : 1)} km`);
export const clock = (sec: number) => { const s = Math.max(0, Math.floor(sec)), h = Math.floor(s / 3600), p = (n: number) => String(n).padStart(2, '0'); return `${h ? h + ':' : ''}${h ? p(Math.floor(s / 60) % 60) : Math.floor(s / 60)}:${p(s % 60)}`; };

/** A number the person typed, or null when it isn't a whole number in range. */
export const whole = (s: string, min: number, max: number) => { const n = /^\s*\d{1,6}\s*$/.test(s) ? +s : NaN; return n >= min && n <= max ? n : null; };

export type Totals = { steps: number; metres: number; minutes: number; trips: number; workouts: number; yoga: number; activities: number; water: number; meals: number; days: number };
/** What a set of days adds up to. `days`: how many have anything moving in them. Phone steps taken during a trip are not added to its distance. */
export function totals(days: MyDayEntry[][]): Totals {
  const t: Totals = { steps: 0, metres: 0, minutes: 0, trips: 0, workouts: 0, yoga: 0, activities: 0, water: 0, meals: 0, days: 0 }, num = (x: unknown) => (typeof x === 'number' && Number.isFinite(x) && x > 0 ? x : 0);
  for (const d of days) {
    const before = t.minutes + t.steps;
    for (const e of d) {
      if (e.kind === 'steps') t.steps += num(e.value?.n);
      else if (e.kind === 'route') { t.trips++; t.metres += num(e.value?.metres); t.minutes += num(e.value?.sec) / 60; }
      else if (e.kind === 'workout') { t.workouts++; t.minutes += num(e.value?.minutes); }
      else if (e.kind === 'yoga') { t.yoga++; t.minutes += num(e.value?.minutes); }
      else if (e.kind === 'activity') { t.activities++; t.minutes += num(e.value?.minutes); }
      else if (e.kind === 'water') t.water += num(e.value);
      else if (e.kind === 'meal') t.meals++;
    }
    if (t.minutes + t.steps > before) t.days++;
  }
  t.minutes = Math.round(t.minutes); t.metres = Math.round(t.metres); return t;
}
export const minutesOf = (d: MyDayEntry[]) => totals([d]).minutes;
