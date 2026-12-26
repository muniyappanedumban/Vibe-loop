// A sky for every hour (features.skyTheme, OFF): the chat background that follows the time of day. Pure (test/chatParts.test.ts). Drawn in a box 220 by 390.
import { between, chance } from './crumbs';
export const LANDS = ['Hills', 'Sea', 'City'] as const; export type Land = (typeof LANDS)[number];
export const landOf = (v?: string | null): Land | null => { const l = v?.startsWith('sky:') ? v.slice(4) : ''; return (LANDS as readonly string[]).includes(l) ? (l as Land) : null; };
const KEYS: [number, string, string, string][] = [[0, '#070b28', '#1b2560', '#2c3a86'], [4.5, '#141a4a', '#4a3a86', '#a35a8a'], [6.5, '#4a6bb8', '#ff9a8a', '#ffe0a0'], [10, '#3fa0ea', '#8fd3ff', '#e6f7ff'], [16, '#3a94dc', '#9ad4f7', '#fff0c8'], [18.5, '#4a3a90', '#ff6b6b', '#ffc36b'], [20.5, '#1a1650', '#5a2f86', '#c0547f'], [24, '#070b28', '#1b2560', '#2c3a86']];
const step = (a: number, b: number, v: number) => { const u = Math.max(0, Math.min(1, (v - a) / (b - a))); return u * u * (3 - 2 * u); };
export type Sky = { colors: [string, string, string]; /** 1 at noon, 0 at night */ day: number; sun: { x: number; y: number; high: number } | null; moon: { x: number; y: number } | null };
export function skyAt(hour: number): Sky {
  const h = ((hour % 24) + 24) % 24; let i = 1; while (KEYS[i][0] < h) i++; const a = KEYS[i - 1], b = KEYS[i], u = (h - a[0]) / (b[0] - a[0]);
  const way = ((h - 6) / 12) * Math.PI, at = (m: number) => ({ x: 110 - Math.cos(m) * 120, y: 258 - Math.sin(m) * 190 }), s = at(way), m = at(way + Math.PI);
  return { colors: [between(a[1], b[1], u), between(a[2], b[2], u), between(a[3], b[3], u)], day: step(5, 8, h) * (1 - step(17.5, 20.5, h)), sun: s.y < 330 ? { ...s, high: Math.max(0, Math.sin(way)) } : null, moon: m.y < 330 ? m : null };
}
const lit = (f: string, day: number) => between('#0b1030', f, 0.22 + day * 0.78);
export type Shape = { d: string; f: string };
export function landShapes(land: Land, sky: Sky): Shape[] {
  const H = 390, W = 220;
  if (land === 'Hills') return ([['#8cc6a0', 262, 22, 0.9], ['#4f9e78', 292, 26, 1.4], ['#24644e', 326, 18, 2]] as const).map(([f, y, h, q], k) => { let d = `M0 ${H}`; for (let x = 0; x <= W; x += 10) d += `L${x} ${(y + Math.sin(x * 0.022 * q + k * 2) * h + Math.sin(x * 0.05 + k) * 5).toFixed(1)}`; return { d: `${d}L${W} ${H}Z`, f: lit(f, sky.day) }; });
  if (land === 'Sea') return [{ d: `M0 268H${W}V${H}H0Z`, f: between(sky.colors[1], '#0a285a', 0.55) }, { d: Array.from({ length: 30 }, (_, k) => { const x = Math.max(0, chance(k, 5) * W - 10); return `M${x.toFixed(1)} ${272 + k * 4}h${(14 + k * 1.5).toFixed(1)}v1.4h${-(14 + k * 1.5).toFixed(1)}Z`; }).join(''), f: 'rgba(255,255,255,.24)' }];
  const houses: Shape[] = [], windows: string[] = [];
  for (let k = 0; k < 11; k++) { const h = 50 + chance(k, 8) * 88, x = k * 21 - 4, y = H - h - 36; houses.push({ d: `M${x} ${y.toFixed(1)}h20V${H}h-20Z`, f: lit(k % 2 ? '#5b6a9a' : '#7a86b0', sky.day) }); for (let j = 0; j < h / 11; j++) for (let q = 0; q < 2; q++) if (chance(k * 9 + q, j) < 0.55) windows.push(`M${k * 21 + q * 8} ${(H - h - 28 + j * 11).toFixed(1)}h4v5h-4Z`); }
  return [...houses, { d: windows.join(''), f: `rgba(255,220,120,${((1 - sky.day) * 0.95 + 0.05).toFixed(2)})` }];
}
export const hourNow = (d = new Date()) => d.getHours() + d.getMinutes() / 60;
/** '#rrggbb' with an opacity in per cent, for the glass of a bubble. */
export const glassOf = (hex: string, pct: number) => (/^#[0-9a-f]{6}$/i.test(hex) ? hex + Math.round(Math.max(0, Math.min(100, pct)) * 2.55).toString(16).padStart(2, '0') : hex);
