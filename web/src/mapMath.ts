/** A flat map for picking an ad's area: degrees to drawing units and back, and the outline of a circle. Same maths as the
 *  Admin Panel's zone map (admin/src/mapShapes.ts); the two apps are built separately, so each carries its own copy. */
export type View = { lat: number; lng: number; span: number };      // centre, and the view's height in degrees of latitude
export const W = 640, H = 460;
export const INDIA: View = { lat: 21.8, lng: 82.7, span: 33 };
const rad = (d: number) => d * Math.PI / 180;
const r4 = (x: number) => Math.round(x * 1e4) / 1e4;       // 4 decimals, as the server stores a radius centre
/* Web Mercator, the projection map-tile providers use, so a background map lines up with what is drawn. */
const merc = (lat: number) => Math.log(Math.tan(Math.PI / 4 + rad(Math.max(-85, Math.min(85, lat))) / 2));
const unmerc = (m: number) => (2 * Math.atan(Math.exp(m)) - Math.PI / 2) * 180 / Math.PI;
export const scaleOf = (v: View) => H / (merc(v.lat + v.span / 2) - merc(v.lat - v.span / 2));
export const toXY = (v: View, lat: number, lng: number): [number, number] => { const k = scaleOf(v); return [W / 2 + rad(lng - v.lng) * k, H / 2 - (merc(lat) - merc(v.lat)) * k]; };
export const toLatLng = (v: View, x: number, y: number): [number, number] => { const k = scaleOf(v); return [r4(unmerc(merc(v.lat) - (y - H / 2) / k)), r4(v.lng + (x - W / 2) / k * 180 / Math.PI)]; };
/** The map tiles that cover a view, each with its place and size in drawing units. */
export type Tile = { z: number; x: number; y: number; left: number; top: number; size: number };
export function tilesFor(v: View, max = 60): Tile[] {
  const k = scaleOf(v); const z = Math.max(2, Math.min(18, Math.round(Math.log2(k * 2 * Math.PI / 256)))); const n = 2 ** z; const size = k * 2 * Math.PI / n;
  const cx = (v.lng + 180) / 360 * n, cy = (1 - merc(v.lat) / Math.PI) / 2 * n; const out: Tile[] = [];
  for (let y = Math.max(0, Math.floor(cy - H / 2 / size)); y <= Math.min(n - 1, Math.floor(cy + H / 2 / size)); y++)
    for (let x = Math.floor(cx - W / 2 / size); x <= Math.floor(cx + W / 2 / size); x++) if (x >= 0 && x < n) out.push({ z, x, y, left: W / 2 + (x - cx) * size, top: H / 2 + (y - cy) * size, size });
  return out.length > max ? [] : out;
}
/** The admin's map background as the server sends it (policy.radius.map): shown only for an https address that names the tile. */
export type MapBg = { url: string; credit?: string; /** the map's own name from the admin (owner 14 Dec); empty = VibeMap */ name?: string };
export const mapNameOf = (m?: MapBg | null) => (m?.name ?? '').trim() || 'VibeMap';
export const bgOk = (m?: MapBg | null): m is MapBg => !!m && /^https:\/\/[^\s"'<>]+$/.test(m.url) && ['{z}', '{x}', '{y}'].every(t => m.url.includes(t));
export const tileUrl = (tpl: string, t: Tile) => tpl.replace('{z}', String(t.z)).replace('{x}', String(t.x)).replace('{y}', String(t.y)).replace('{s}', 'a');
export const ring = (lat: number, lng: number, km: number, n = 48): [number, number][] =>
  Array.from({ length: n }, (_, i) => { const a = rad(360 / n * i); return [lat + km * Math.sin(a) / 111.32, lng + km * Math.cos(a) / (111.32 * Math.max(0.2, Math.cos(rad(lat))))] as [number, number]; });
/** A view that shows a circle of km around a point with room to spare. */
export const viewFor = (lat: number, lng: number, km: number): View => ({ lat, lng, span: Math.min(33, Math.max(0.05, km * 4 / 111.32)) });
export const CITIES: [string, number, number][] = [
  ['Delhi', 28.61, 77.21], ['Mumbai', 19.08, 72.88], ['Kolkata', 22.57, 88.36], ['Chennai', 13.08, 80.27], ['Bengaluru', 12.97, 77.59], ['Hyderabad', 17.39, 78.49],
  ['Ahmedabad', 23.02, 72.57], ['Jaipur', 26.91, 75.79], ['Lucknow', 26.85, 80.95], ['Patna', 25.59, 85.14], ['Bhopal', 23.26, 77.41], ['Raipur', 21.25, 81.63],
  ['Bhubaneswar', 20.3, 85.82], ['Ranchi', 23.34, 85.31], ['Guwahati', 26.14, 91.74], ['Thiruvananthapuram', 8.52, 76.94], ['Chandigarh', 30.73, 76.78], ['Dehradun', 30.32, 78.03],
  ['Srinagar', 34.08, 74.8], ['Panaji', 15.49, 73.83], ['Imphal', 24.82, 93.94], ['Port Blair', 11.62, 92.73], ['Puducherry', 11.94, 79.81], ['Coimbatore', 11.02, 76.96],
  ['Madurai', 9.93, 78.12], ['Dharmapuri', 12.12, 78.16], ['Pune', 18.52, 73.86], ['Nagpur', 21.15, 79.09], ['Visakhapatnam', 17.69, 83.22], ['Kochi', 9.93, 76.27], ['Surat', 21.17, 72.83], ['Varanasi', 25.32, 82.97],
];
