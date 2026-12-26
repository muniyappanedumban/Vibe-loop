// The map that clears where you have been (features.exploreFog, OFF; owner yes 26 Dec 2026). The country lies in mist; a square of about two kilometres clears when the person is there with the map open. The squares stay
// on the phone, for each account by itself: our servers never get them, and sharing is a picture the person makes. Pure (test/engines26f.test.ts).
export const CELL = 0.02;
/** The day a square was last seen (days since 1970) by its key "row:column" in base 36. */
export type Seen = Record<string, number>;
export type Places = { states: Record<string, number>; districts: Record<string, number> };
const RAD = Math.PI / 180, b36 = (n: number) => n.toString(36);
const at = (v: number) => Math.floor(v / CELL + 1e-7);      // a place exactly on a line belongs to one square, always the same one
export const cellOf = (lat: number, lon: number) => `${b36(at(lat + 90))}:${b36(at(lon + 180))}`;
export const cornerOf = (k: string): [number, number] => { const [r, c] = k.split(':'); return [parseInt(r, 36) * CELL - 90, parseInt(c, 36) * CELL - 180]; };
export const inIndia = (lat: number, lon: number) => lat > 6 && lat < 37.6 && lon > 68 && lon < 97.6;
export type Fix = { lat: number; lon: number; ms: number; off?: number | null };
/** Adds where the person is. A rough fix (over `rough` metres) or one that jumped faster than a plane is left out. Between two fixes of one ride the squares on the way clear too. */
export function add(seen: Seen, f: Fix, before: Fix | null, rough = 1500): { seen: Seen; fresh: string[] } {
  if (!Number.isFinite(f.lat) || !Number.isFinite(f.lon) || !inIndia(f.lat, f.lon) || (f.off ?? 0) > rough) return { seen, fresh: [] }; const day = Math.floor(f.ms / 86_400_000), keys = new Set([cellOf(f.lat, f.lon)]);
  if (before && f.ms > before.ms) { const d = km(before, f), min = (f.ms - before.ms) / 60_000; if (d / Math.max(min / 60, 0.01) > 1100 && d > 5) return { seen, fresh: [] }; if (min <= 20 && d < 45) { const n = Math.ceil(d / 1); for (let i = 1; i < n; i++) keys.add(cellOf(before.lat + (f.lat - before.lat) * i / n, before.lon + (f.lon - before.lon) * i / n)); } }
  const fresh = [...keys].filter(k => seen[k] === undefined); if (!fresh.length && [...keys].every(k => seen[k] === day)) return { seen, fresh: [] }; const next = { ...seen }; for (const k of keys) next[k] = day; return { seen: next, fresh };
}
export function km(a: { lat: number; lon: number }, b: { lat: number; lon: number }): number { const x = Math.sin((b.lat - a.lat) * RAD / 2) ** 2 + Math.cos(a.lat * RAD) * Math.cos(b.lat * RAD) * Math.sin((b.lon - a.lon) * RAD / 2) ** 2; return 12742 * Math.asin(Math.min(1, Math.sqrt(x))); }
/** Keeps what the admin allows: the last `days` days (0 = for ever) and at most `most` squares, the newest first. */
export function kept(seen: Seen, days: number, most: number, now: number): Seen { const today = Math.floor(now / 86_400_000); let l = Object.entries(seen); if (days > 0) l = l.filter(([, d]) => today - d <= days); if (l.length > most) l = l.sort((a, b) => b[1] - a[1]).slice(0, most); return l.length === Object.keys(seen).length ? seen : Object.fromEntries(l); }
export const areaOf = (seen: Seen) => Object.keys(seen).reduce((a, k) => a + (CELL * 111.32) ** 2 * Math.cos((cornerOf(k)[0] + CELL / 2) * RAD), 0);
export type View = { n: number; s: number; e: number; w: number };
export type Box = { x: number; y: number; w: number; h: number };
const merc = (lat: number) => Math.log(Math.tan(Math.PI / 4 + Math.max(-85, Math.min(85, lat)) * RAD / 2));
/** The clear squares of a view as few boxes: neighbours in a row become one, and far out where a square would be a dot they are gathered into bigger ones. */
export function clear(seen: Seen, v: View, width: number, height: number, least = 5, wide = 1): Box[] {      // `wide`: never finer than so many squares (a picture for others uses 8, about 17 km)
  const px = (width / Math.max(1e-6, v.e - v.w)) * CELL, group = Math.max(wide, 2 ** Math.ceil(Math.log2(Math.max(1, least / px)))), rows = new Map<number, Set<number>>(), top = merc(v.n), all = top - merc(v.s) || 1;
  for (const k of Object.keys(seen)) { const [r, c] = k.split(':').map(x => Math.floor(parseInt(x, 36) / group)); const lat = r * group * CELL - 90, lon = c * group * CELL - 180, g = group * CELL; if (lat > v.n || lat + g < v.s || lon > v.e || lon + g < v.w) continue; (rows.get(r) ?? rows.set(r, new Set()).get(r)!).add(c); }
  const X = (lon: number) => (lon - v.w) / (v.e - v.w) * width, Y = (lat: number) => (top - merc(lat)) / all * height, out: Box[] = [];
  for (const [r, set] of [...rows].sort((a, b) => b[0] - a[0])) { const cs = [...set].sort((a, b) => a - b); let from = cs[0], to = cs[0]; const push = () => { const g = group * CELL, x = X(from * g - 180), y = Y((r + 1) * g - 90); out.push({ x, y, w: X((to + 1) * g - 180) - x, h: Y(r * g - 90) - y }); }; for (const c of cs.slice(1)) { if (c === to + 1) to = c; else { push(); from = to = c; } } push(); }
  return out;
}
/** Seven steps of what has been seen; each badge once, with how far the next one is. */
export const BADGES: { id: string; what: 'cells' | 'states' | 'districts' | 'far'; at: number }[] = [{ id: 'first', what: 'cells', at: 1 }, { id: 'near', what: 'cells', at: 10 }, { id: 'town', what: 'cells', at: 40 }, { id: 'rider', what: 'cells', at: 150 }, { id: 'rover', what: 'cells', at: 600 }, { id: 'far100', what: 'far', at: 100 }, { id: 'far500', what: 'far', at: 500 }, { id: 'far1500', what: 'far', at: 1500 }, { id: 'd5', what: 'districts', at: 5 }, { id: 'd25', what: 'districts', at: 25 }, { id: 'd100', what: 'districts', at: 100 }, { id: 's2', what: 'states', at: 2 }, { id: 's5', what: 'states', at: 5 }, { id: 's12', what: 'states', at: 12 }, { id: 's36', what: 'states', at: 36 }];
export type Sums = { cells: number; km2: number; states: number; districts: number; far: number };
/** The two farthest places apart: only the squares at the edges can be it. */
export function farthest(seen: Seen): number { const p = Object.keys(seen).map(k => { const [lat, lon] = cornerOf(k); return { lat: lat + CELL / 2, lon: lon + CELL / 2 }; }); if (p.length < 2) return 0; const edge = new Set<typeof p[number]>(); for (let a = 0; a < 180; a += 10) { const cx = Math.cos(a * RAD), cy = Math.sin(a * RAD); let lo = p[0], hi = p[0]; for (const q of p) { const v = q.lon * cx + q.lat * cy; if (v < lo.lon * cx + lo.lat * cy) lo = q; if (v > hi.lon * cx + hi.lat * cy) hi = q; } edge.add(lo); edge.add(hi); } const l = [...edge]; let best = 0; for (let i = 0; i < l.length; i++) for (let j = i + 1; j < l.length; j++) best = Math.max(best, km(l[i], l[j])); return best; }
export const sumsOf = (seen: Seen, p: Places): Sums => ({ cells: Object.keys(seen).length, km2: areaOf(seen), states: Object.keys(p.states).length, districts: Object.keys(p.districts).length, far: farthest(seen) });
export const badges = (s: Sums) => BADGES.map(b => ({ ...b, have: Math.min(b.at, Math.floor(s[b.what])), got: s[b.what] >= b.at }));
/** What the phone's own map says about a place → the state and the district, kept with the day they were first seen. */
export function visit(p: Places, region: string | null | undefined, district: string | null | undefined, day: number): Places { const s = (region ?? '').trim().slice(0, 60), d = (district ?? '').trim().slice(0, 60); if (!s) return p; const states = p.states[s] !== undefined ? p.states : { ...p.states, [s]: day }, key = `${d}, ${s}`, districts = !d || p.districts[key] !== undefined ? p.districts : { ...p.districts, [key]: day }; return states === p.states && districts === p.districts ? p : { states, districts }; }
export function readSeen(raw: unknown): Seen { const out: Seen = {}; if (raw && typeof raw === 'object') for (const [k, v] of Object.entries(raw as object)) if (/^[0-9a-z]{1,4}:[0-9a-z]{1,4}$/.test(k) && Number.isFinite(v)) out[k] = +(v as number); return out; }

export const INDIA_VIEW: View = { n: 37.6, s: 6, w: 67.4, e: 98.2 };
/** What a window of so many points shows of the map at this zoom (tiles of 256). */
export function viewOf(mid: { lat: number; lng: number }, z: number, width: number, height: number): View { const n = 256 * 2 ** z, y = (Math.PI - merc(mid.lat)) / (2 * Math.PI) * n, back = (v: number) => (2 * Math.atan(Math.exp(Math.PI - v / n * 2 * Math.PI)) - Math.PI / 2) / RAD, d = width / 2 / n * 360; return { n: back(y - height / 2), s: back(y + height / 2), w: mid.lng - d, e: mid.lng + d }; }
export type Kept = { on: boolean; seen: Seen; places: Places; got: Record<string, number> };
export const NO_MAP: Kept = { on: false, seen: {}, places: { states: {}, districts: {} }, got: {} };
const days = (x: unknown, most: number): Record<string, number> => { const o: Record<string, number> = {}; if (x && typeof x === 'object') for (const [k, v] of Object.entries(x as object).slice(0, most)) if (k.length <= 130 && Number.isFinite(v)) o[k] = +(v as number); return o; };
export const readKept = (r: any): Kept => ({ on: r?.on === true, seen: readSeen(r?.seen), places: { states: days(r?.places?.states, 60), districts: days(r?.places?.districts, 1200) }, got: days(r?.got, 40) });
/** A badge keeps the day it was earned, also when old squares are forgotten later. */
export function earned(k: Kept, day: number): { kept: Kept; fresh: string[] } { const fresh = badges(sumsOf(k.seen, k.places)).filter(b => b.got && k.got[b.id] === undefined).map(b => b.id); return fresh.length ? { kept: { ...k, got: { ...k.got, ...Object.fromEntries(fresh.map(id => [id, day])) } }, fresh } : { kept: k, fresh }; }
