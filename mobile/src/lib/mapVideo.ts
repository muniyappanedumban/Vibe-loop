// Map video, the pure part (components/MapVideo): the points, their words as draw steps for the one drawing sheet, and the size of the film.
import { cardLines } from './cardLines';
import type { Op } from './designKinds';

export type MapPoint = { name: string; text: string; lat?: number; lng?: number };
export const FILM = { w: 540, h: 960 }, POINT_MAX = 140;
/** Points with nothing written are left out. */
export const onLine = (p: MapPoint[]): MapPoint[] => p.map(x => ({ ...x, name: x.name.trim(), text: x.text.replace(/\s+/g, ' ').trim() })).filter(x => x.name || x.text);
export const ready = (p: MapPoint[]) => onLine(p).length > 0;
export const filmMb = (sec: number, fps: number) => Math.max(1, Math.round(sec * fps * 0.095));      // about 95 KB for each picture as it is sent
export const flightId = (r: () => number = Math.random) => Array.from({ length: 24 }, () => Math.floor(r() * 16).toString(16)).join('');
/** One point over the picture, on a sheet of 360 by 640. Everything else stays clear. */
export function wordOps(p: MapPoint, id: string): Op[] { const a = cardLines(p.name, 24, 2).filter(Boolean), b = p.text ? cardLines(p.text, 38, 4) : []; const h = a.length * 27 + b.length * 20 + 22, top = 560 - h; const out: Op[] = [{ t: 'rect', x: 18, y: top, w: 324, h, r: 16, fill: '#0A0E1E', opacity: 0.62 }];
  let y = top + 30; for (const l of a) { out.push({ t: 'text', x: 180, y, size: 22, weight: '800', anchor: 'middle', fill: '#FFD24A', text: l }); y += 27; } y -= 4; for (const l of b) { out.push({ t: 'text', x: 180, y, size: 15, weight: '700', anchor: 'middle', fill: '#FFFFFF', text: l }); y += 20; }
  if (id) out.push({ t: 'text', x: 342, y: 32, size: 13, weight: '700', anchor: 'end', fill: '#FFFFFF', text: id }); return out; }
