// The pictures of one day for the wallpaper (features.liveWallpaper): at which moments of today they are made, and what the wallpaper of the phone is told. Pure, tested in test/dayWall.test.ts. The phone's side: modules/loopvib-wall.
import { crossings, sun } from './astro';
export type Way = 'r' | 'f' | 'b';       // morning, evening, both
export type Shot = { file: string; ms: number; up: number; way: Way };
const IST = 5.5 * 3_600_000, DAY = 86_400_000;
/** Midnight in India before `ms`. */
export const midnight = (ms: number): number => Math.floor((ms + IST) / DAY) * DAY - IST;
/** Eight moments: deep night, dawn, sunrise, morning, noon, afternoon, sunset, dusk. The wallpaper mixes the two that lie on each side of the sun's height. */
export function shots(ms: number, at: [number, number]): Shot[] {
  const from = midnight(ms), up = (t: number) => sun(t, at[0], at[1]).up, find = (level: number, rising: boolean) => crossings(up, from, level).find(c => c.rising === rising)?.ms, out: Shot[] = [], add = (level: number, way: Way, file: string) => { const t = find(level, way === 'r'); if (t !== undefined) out.push({ file, ms: t, up: level, way }); };
  add(-6, 'r', 'dawn.png'); add(1, 'r', 'rise.png'); add(14, 'r', 'morning.png'); const a = find(0, true), b = find(0, false); if (a !== undefined && b !== undefined) out.push({ file: 'noon.png', ms: Math.round((a + b) / 2), up: Math.round(up((a + b) / 2) * 100) / 100, way: 'b' });
  add(14, 'f', 'late.png'); add(1, 'f', 'set.png'); add(-6, 'f', 'dusk.png'); const n = find(-18, false); if (n !== undefined) out.push({ file: 'night.png', ms: n, up: -18, way: 'b' }); return out;
}
export type Tell = { lat: number; lng: number; fps: number; still: boolean; stamp: number; frames?: { up: number; way: Way; file: string }[]; photo?: string };
export const forSky = (s: Shot[], at: [number, number], fps: number, still: boolean, stamp: number): Tell => ({ lat: at[0], lng: at[1], fps, still, stamp, frames: s.map(({ up, way, file }) => ({ up, way, file })) });
export const forPhoto = (at: [number, number], fps: number, still: boolean, stamp: number): Tell => ({ lat: at[0], lng: at[1], fps, still, stamp, photo: 'photo.jpg' });
