/** Drawn map areas for zones: the same rules as backend/app/map_shapes.py, so what the admin sees is what the server decides. */
export type Shape = { type: 'circle' | 'hexagon'; lat: number; lng: number; km: number } | { type: 'polygon'; points: [number, number][] };
export const LAT: [number, number] = [6, 37.6]; export const LNG: [number, number] = [68, 97.5];
export const MAX_KM = 500; export const MAX_POINTS = 60; export const MAX_SHAPES = 20;
const rad = (d: number) => d * Math.PI / 180;
export const inIndia = (lat: number, lng: number) => Number.isFinite(lat) && Number.isFinite(lng) && lat >= LAT[0] && lat <= LAT[1] && lng >= LNG[0] && lng <= LNG[1];

export function kmBetween(aLat: number, aLng: number, bLat: number, bLng: number): number {
  const p = rad(aLat), q = rad(bLat), d = q - p, e = rad(bLng - aLng);
  const h = Math.sin(d / 2) ** 2 + Math.cos(p) * Math.cos(q) * Math.sin(e / 2) ** 2;
  return 6371 * 2 * Math.asin(Math.min(1, Math.sqrt(h)));
}
const r6 = (x: number) => Math.round(x * 1e6) / 1e6;
/** Corners of a regular shape with n sides, km from the centre (6 = hexagon; 48 draws a circle's outline). */
export const ringPoints = (lat: number, lng: number, km: number, n = 6): [number, number][] =>
  Array.from({ length: n }, (_, i) => { const a = rad(360 / n * i); return [r6(lat + km * Math.sin(a) / 111.32), r6(lng + km * Math.cos(a) / (111.32 * Math.max(0.2, Math.cos(rad(lat)))))] as [number, number]; });
export const pointsOf = (s: Shape): [number, number][] => s.type === 'polygon' ? s.points : ringPoints(s.lat, s.lng, s.km, s.type === 'hexagon' ? 6 : 48);

export function areaKm2(s: Shape): number {
  if (s.type === 'circle') return Math.PI * s.km ** 2;
  const pts = s.type === 'polygon' ? s.points : ringPoints(s.lat, s.lng, s.km, 6); const lat0 = pts.reduce((a, p) => a + p[0], 0) / pts.length; const kx = 111.32 * Math.cos(rad(lat0));
  const xy = pts.map(p => [p[1] * kx, p[0] * 111.32]);
  return Math.abs(xy.reduce((a, p, i) => { const q = xy[(i + 1) % xy.length]; return a + p[0] * q[1] - q[0] * p[1]; }, 0)) / 2;
}
export function contains(s: Shape, lat: number, lng: number): boolean {
  if (s.type === 'circle') return kmBetween(s.lat, s.lng, lat, lng) <= s.km;
  const pts = s.type === 'polygon' ? s.points : ringPoints(s.lat, s.lng, s.km, 6); let inside = false;
  for (let i = 0, j = pts.length - 1; i < pts.length; j = i++) { const [yi, xi] = pts[i], [yj, xj] = pts[j]; if ((yi > lat) !== (yj > lat) && lng < (xj - xi) * (lat - yi) / (yj - yi) + xi) inside = !inside; }
  return inside;
}
/** Why a shape is refused, in the admin's words; null when it is good. */
export function shapeError(s: Shape): string | null {
  if (s.type === 'polygon') {
    if (s.points.length < 3 || s.points.length > MAX_POINTS) return `A polygon has 3 to ${MAX_POINTS} corners`;
    if (s.points.some(p => !inIndia(p[0], p[1]))) return 'Every corner must be inside India';
    return areaKm2(s) < 0.01 ? 'The polygon has no area' : null;
  }
  if (!inIndia(s.lat, s.lng)) return 'The centre must be inside India';
  return s.km >= 0.1 && s.km <= MAX_KM ? null : `The size is 0.1 to ${MAX_KM} km`;
}
export const shapeText = (s: Shape) => s.type === 'polygon' ? `Polygon, ${s.points.length} corners, about ${Math.round(areaKm2(s)).toLocaleString('en-IN')} sq km`
  : `${s.type === 'circle' ? 'Circle' : 'Hexagon'}, ${s.km} km around ${s.lat.toFixed(4)}, ${s.lng.toFixed(4)}`;

/** Flat map of a view box: degrees to drawing units and back. Longitude is squeezed by the view's mid latitude so shapes keep their form. */
export type View = { lat: number; lng: number; span: number };      // centre and height in degrees of latitude
export const W = 720, H = 560;
export const INDIA: View = { lat: 21.8, lng: 82.7, span: 33 };
/* Web Mercator, the projection every map-tile provider uses, so a background map lines up with what is drawn. */
const merc = (lat: number) => Math.log(Math.tan(Math.PI / 4 + rad(Math.max(-85, Math.min(85, lat))) / 2));
const unmerc = (m: number) => (2 * Math.atan(Math.exp(m)) - Math.PI / 2) * 180 / Math.PI;
/** Drawing units per radian of longitude for a view (its span of latitude fills the height). */
export const scaleOf = (v: View) => H / (merc(v.lat + v.span / 2) - merc(v.lat - v.span / 2));
export const toXY = (v: View, lat: number, lng: number): [number, number] => { const k = scaleOf(v); return [W / 2 + rad(lng - v.lng) * k, H / 2 - (merc(lat) - merc(v.lat)) * k]; };
export const toLatLng = (v: View, x: number, y: number): [number, number] => { const k = scaleOf(v); return [r6(unmerc(merc(v.lat) - (y - H / 2) / k)), r6(v.lng + (x - W / 2) / k * 180 / Math.PI)]; };

/** The map tiles that cover a view: zoom level, and each tile's place and size in drawing units. */
export type Tile = { z: number; x: number; y: number; left: number; top: number; size: number };
export function tilesFor(v: View, max = 60): Tile[] {
  const k = scaleOf(v); const z = Math.max(2, Math.min(18, Math.round(Math.log2(k * 2 * Math.PI / 256)))); const n = 2 ** z; const size = k * 2 * Math.PI / n;
  const wx = (lng: number) => (lng + 180) / 360 * n, wy = (lat: number) => (1 - merc(lat) / Math.PI) / 2 * n;      // world position in tiles
  const cx = wx(v.lng), cy = wy(v.lat); const x0 = Math.floor(cx - W / 2 / size), x1 = Math.floor(cx + W / 2 / size), y0 = Math.floor(cy - H / 2 / size), y1 = Math.floor(cy + H / 2 / size);
  const out: Tile[] = [];
  for (let y = Math.max(0, y0); y <= Math.min(n - 1, y1); y++) for (let x = x0; x <= x1; x++) { if (x < 0 || x >= n) continue; out.push({ z, x, y, left: W / 2 + (x - cx) * size, top: H / 2 + (y - cy) * size, size }); }
  return out.length > max ? [] : out;
}
/** What the admin saved for the map background. The address must be https and name the tile ({z}, {x}, {y}). */
export type TileCfg = { on?: boolean; url?: string; credit?: string; /** the map's own name on every map (owner 14 Dec); empty = VibeMap */ name?: string };
export const MAP_NAME = 'VibeMap';
export const mapNameOf = (c?: TileCfg | null) => (c?.name ?? '').trim().replace(/\s+/g, ' ').slice(0, 24) || MAP_NAME;
export const tileUrlError = (u: string): string | null => !u.trim() ? 'Type the map address' : !/^https:\/\/[^\s"'<>]+$/.test(u.trim()) ? 'The address must start with https://'
  : ['{z}', '{x}', '{y}'].some(t => !u.includes(t)) ? 'The address must contain {z}, {x} and {y}' : null;
export const tileUrl = (tpl: string, t: Tile) => tpl.trim().replace('{z}', String(t.z)).replace('{x}', String(t.x)).replace('{y}', String(t.y)).replace('{s}', 'a');
export const tilesOn = (c?: TileCfg | null) => !!c && c.on === true && !!c.url && tileUrlError(c.url) === null;

/** State and territory capitals: landmarks so staff can find their place on the map. Public facts; nothing about people. */
export const CITIES: [string, number, number][] = [
  ['Delhi', 28.61, 77.21], ['Mumbai', 19.08, 72.88], ['Kolkata', 22.57, 88.36], ['Chennai', 13.08, 80.27], ['Bengaluru', 12.97, 77.59], ['Hyderabad', 17.39, 78.49],
  ['Ahmedabad', 23.02, 72.57], ['Jaipur', 26.91, 75.79], ['Lucknow', 26.85, 80.95], ['Patna', 25.59, 85.14], ['Bhopal', 23.26, 77.41], ['Raipur', 21.25, 81.63],
  ['Bhubaneswar', 20.3, 85.82], ['Ranchi', 23.34, 85.31], ['Guwahati', 26.14, 91.74], ['Thiruvananthapuram', 8.52, 76.94], ['Chandigarh', 30.73, 76.78], ['Dehradun', 30.32, 78.03],
  ['Shimla', 31.1, 77.17], ['Srinagar', 34.08, 74.8], ['Leh', 34.15, 77.58], ['Panaji', 15.49, 73.83], ['Amaravati', 16.51, 80.52], ['Imphal', 24.82, 93.94],
  ['Shillong', 25.58, 91.89], ['Aizawl', 23.73, 92.72], ['Kohima', 25.67, 94.11], ['Agartala', 23.83, 91.29], ['Gangtok', 27.33, 88.61], ['Itanagar', 27.08, 93.61],
  ['Port Blair', 11.62, 92.73], ['Puducherry', 11.94, 79.81], ['Kavaratti', 10.57, 72.64], ['Coimbatore', 11.02, 76.96], ['Madurai', 9.93, 78.12], ['Dharmapuri', 12.12, 78.16],
  ['Pune', 18.52, 73.86], ['Nagpur', 21.15, 79.09], ['Visakhapatnam', 17.69, 83.22], ['Kochi', 9.93, 76.27], ['Surat', 21.17, 72.83], ['Varanasi', 25.32, 82.97],
];

/** Where to draw each state's total on the map (its capital). Codes as the server stores them; TS/TG and OD/OR are one state each. */
export const STATE_AT: Record<string, [number, number]> = {
  AN: [11.62, 92.73], AP: [16.51, 80.52], AR: [27.08, 93.61], AS: [26.14, 91.74], BR: [25.59, 85.14], CH: [30.73, 76.78], CG: [21.25, 81.63], CT: [21.25, 81.63], DH: [20.4, 72.83], DD: [20.4, 72.83], DN: [20.27, 73.02],
  DL: [28.61, 77.21], GA: [15.49, 73.83], GJ: [23.22, 72.65], HR: [29.06, 76.09], HP: [31.1, 77.17], JK: [34.08, 74.8], JH: [23.34, 85.31], KA: [12.97, 77.59], KL: [8.52, 76.94], LA: [34.15, 77.58], LD: [10.57, 72.64],
  MP: [23.26, 77.41], MH: [19.08, 72.88], MN: [24.82, 93.94], ML: [25.58, 91.89], MZ: [23.73, 92.72], NL: [25.67, 94.11], OD: [20.3, 85.82], OR: [20.3, 85.82], PY: [11.94, 79.81], PB: [30.9, 75.85], RJ: [26.91, 75.79],
  SK: [27.33, 88.61], TN: [13.08, 80.27], TS: [17.39, 78.49], TG: [17.39, 78.49], TR: [23.83, 91.29], UP: [26.85, 80.95], UK: [30.32, 78.03], UT: [30.32, 78.03], WB: [22.57, 88.36],
};
/** Bubble size for a total: area grows with the count, between 6 and 34 units. */
export const bubble = (n: number, max: number) => max <= 0 ? 6 : 6 + 28 * Math.sqrt(Math.max(0, n) / max);
