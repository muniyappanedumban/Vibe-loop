// The shape of a friend flame (features.flamePage, OFF). Pure (test/chatParts.test.ts). Drawn in a box 220 wide, its foot at 110, 226.
import { chance } from './crumbs';
const ease = (u: number) => u * u * (3 - 2 * u);
export function noise(x: number, y: number): number { const a = Math.floor(x), b = Math.floor(y), u = ease(x - a), v = ease(y - b); const top = chance(a, b) + (chance(a + 1, b) - chance(a, b)) * u, low = chance(a, b + 1) + (chance(a + 1, b + 1) - chance(a, b + 1)) * u; return top + (low - top) * v; }
/** One tongue: s its size, sp makes the three different, t seconds. */
export function tongue(s: number, sp: number, t: number): string {
  const n = 44, cx = 110, cy = 226, out: string[] = [], tall = (150 + 22 * Math.sin(t * 4 + sp)) * s;
  for (let i = 0; i <= n; i++) {
    const u = i / n, v = 1 - Math.abs(u * 2 - 1), d = u < 0.5 ? -1 : 1; const w = 66 * s * Math.sin(Math.PI * (v * 0.8 + 0.2) ** 0.62) * (1 - v) ** 0.12 * (1 + 0.16 * (noise(v * 4 + d * 3 + sp, t * 3 - v * 3) - 0.5));
    out.push(`${(cx + d * w * (1 - v ** 5) + Math.sin(t * 5 - v * 5 + sp) * 13 * s * v * v + (d > 0 ? 6 : -3) * s * Math.sin(v * 7)).toFixed(1)} ${(cy - tall * v ** 1.12).toFixed(1)}`);
  }
  return `M${out.join('L')}Z`;
}
export const flameSize = (days: number) => 0.5 + Math.min(1, Math.log10(days + 1) / 2.56) * 0.62;
export type FlameState = 'fed' | 'ice' | 'out' | 'warm' | 'lit';
/** warm: alive, not fed today and under four hours left. Without a time (people under 18 are never hurried) it is just lit. */
export function flameState(d: { current: number; todayDone: boolean; frozen?: boolean; endsAt?: number }, now: number): FlameState { return d.current <= 0 ? 'out' : d.todayDone ? 'fed' : d.frozen ? 'ice' : d.endsAt && d.endsAt - now < 4 * 3600_000 ? 'warm' : 'lit'; }
export const hoursLeft = (endsAt: number | undefined, now: number) => (endsAt ? Math.max(0, Math.ceil((endsAt - now) / 3600_000)) : null);
