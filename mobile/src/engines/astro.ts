// Where the sun, the moon, the planets and the stars stand (liveSky and starMap, both OFF; owner yes 26 Dec 2026). Worked out on the phone from time and place, so it needs no network. Good to about a tenth of a
// degree for the sun and the stars, a third for the moon, a few tenths for the planets until 2050: far finer than a finger held up to the sky. Pure, no imports (test/engines26s.test.ts).
const RAD = Math.PI / 180, DAY = 86_400_000;
const s = (d: number) => Math.sin(d * RAD), c = (d: number) => Math.cos(d * RAD), turn = (d: number) => ((d % 360) + 360) % 360;
/** Days since noon of 1 January 2000. */
export const days = (ms: number) => ms / DAY + 2440587.5 - 2451545;
export type Spot = { ra: number; de: number };
/** How high above the horizon, and in which direction (0 north, 90 east), in degrees. */
export type Seen = { up: number; dir: number };
const tilt = (d: number) => 23.439 - 0.00000036 * d;
const fromEcliptic = (lon: number, lat: number, d: number): Spot => { const e = tilt(d), x = c(lat) * c(lon), y = c(e) * c(lat) * s(lon) - s(e) * s(lat), z = s(e) * c(lat) * s(lon) + c(e) * s(lat); return { ra: turn(Math.atan2(y, x) / RAD), de: Math.asin(Math.max(-1, Math.min(1, z))) / RAD }; };
export const starTime = (ms: number, lon: number) => turn(280.46061837 + 360.98564736629 * days(ms) + lon);
export function seen(p: Spot, ms: number, lat: number, lon: number): Seen {
  const h = starTime(ms, lon) - p.ra, up = Math.asin(Math.max(-1, Math.min(1, s(lat) * s(p.de) + c(lat) * c(p.de) * c(h)))) / RAD; return { up, dir: turn(Math.atan2(-c(p.de) * s(h), c(lat) * s(p.de) - s(lat) * c(p.de) * c(h)) / RAD) };
}
/** Air lifts what is low: the sun is still seen when it is really just under the edge. */
export const lifted = (up: number) => up < -1 ? up : up + 1.02 / Math.tan((up + 10.3 / (up + 5.11)) * RAD) / 60;
export const sunLongitude = (ms: number) => { const d = days(ms), g = 357.529 + 0.98560028 * d; return turn(280.459 + 0.98564736 * d + 1.915 * s(g) + 0.02 * s(2 * g)); };
export const sunSpot = (ms: number): Spot => fromEcliptic(sunLongitude(ms), 0, days(ms));
export const sun = (ms: number, lat: number, lon: number): Seen => seen(sunSpot(ms), ms, lat, lon);
const moonPath = (ms: number) => { const t = days(ms) / 36525; return { lon: turn(218.32 + 481267.881 * t + 6.29 * s(135 + 477198.87 * t) - 1.27 * s(259.3 - 413335.36 * t) + 0.66 * s(235.7 + 890534.22 * t) + 0.21 * s(269.9 + 954397.74 * t) - 0.19 * s(357.5 + 35999.05 * t) - 0.11 * s(186.5 + 966404.03 * t)), lat: 5.13 * s(93.3 + 483202.02 * t) + 0.28 * s(228.2 + 960400.89 * t) - 0.28 * s(318.3 + 6003.15 * t) - 0.17 * s(217.6 - 407332.21 * t), near: 0.9508 + 0.0518 * c(135 + 477198.87 * t) }; };
export const moonLongitude = (ms: number) => moonPath(ms).lon;
/** The moon is so near that it looks lower from here than from the middle of the earth. */
export const moon = (ms: number, lat: number, lon: number): Seen => { const m = moonPath(ms), v = seen(fromEcliptic(m.lon, m.lat, days(ms)), ms, lat, lon); return { up: v.up - m.near * c(v.up), dir: v.dir }; };
/** How far the moon has gone round: 0 new, 0.25 half and growing, 0.5 full, 0.75 half and shrinking; and how much of it is lit. */
export function moonFace(ms: number): { age: number; lit: number; grows: boolean } { const m = moonPath(ms), gap = turn(m.lon - sunLongitude(ms)); return { age: gap / 360, lit: (1 - c(m.lat) * c(gap)) / 2, grows: gap < 180 }; }
/** One of the thirty tithis (1–30; 1–15 the bright half), and the nakshatra the moon stands in (0–26), counted as in India (Lahiri). */
export function moonDay(ms: number): { tithi: number; nakshatra: number } { const d = days(ms), m = moonPath(ms).lon, off = 23.853 + 0.0000382 * d; return { tithi: Math.floor(turn(m - sunLongitude(ms)) / 12) + 1, nakshatra: Math.floor(turn(m - off) / (360 / 27)) }; }
/** Sunrise, sunset, moonrise … : the times within the 24 hours from `from` when something goes through a height. */
export function crossings(at: (ms: number) => number, from: number, level: number, hours = 24): { ms: number; rising: boolean }[] {
  const out: { ms: number; rising: boolean }[] = [], step = 10 * 60_000; let a = at(from) - level; for (let t = from + step; t <= from + hours * 3_600_000; t += step) { const b = at(t) - level; if (a === 0 || (a < 0) !== (b < 0)) { let lo = t - step, hi = t; for (let i = 0; i < 14; i++) { const m = (lo + hi) / 2; if ((at(m) - level < 0) === (a < 0)) lo = m; else hi = m; } out.push({ ms: Math.round((lo + hi) / 2), rising: b > a }); } a = b; } return out;
}
export const SUN_EDGE = -0.833;
// The planets' ways round the sun, from the public table of the Jet Propulsion Laboratory (1800–2050): half the long side, roundness, tilt, place, nearest point, knot; and each one's change in a hundred years.
const WAY: Record<string, number[]> = {
  earth: [1.00000261, 0.01671123, -0.00001531, 100.46457166, 102.93768193, 0, 0.00000562, -0.00004392, -0.01294668, 35999.37244981, 0.32327364, 0], mercury: [0.38709927, 0.20563593, 7.00497902, 252.2503235, 77.45779628, 48.33076593, 0.00000037, 0.00001906, -0.00594749, 149472.67411175, 0.16047689, -0.12534081],
  venus: [0.72333566, 0.00677672, 3.39467605, 181.9790995, 131.60246718, 76.67984255, 0.0000039, -0.00004107, -0.0007889, 58517.81538729, 0.00268329, -0.27769418], mars: [1.52371034, 0.0933941, 1.84969142, -4.55343205, -23.94362959, 49.55953891, 0.00001847, 0.00007882, -0.00813131, 19140.30268499, 0.44441088, -0.29257343],
  jupiter: [5.202887, 0.04838624, 1.30439695, 34.39644051, 14.72847983, 100.47390909, -0.00011607, -0.00013253, -0.00183714, 3034.74612775, 0.21252668, 0.20469106], saturn: [9.53667594, 0.05386179, 2.48599187, 49.95424423, 92.59887831, 113.66242448, -0.0012506, -0.00050991, 0.00193609, 1222.49362201, -0.41897216, -0.28867794] };
export const PLANETS = ['mercury', 'venus', 'mars', 'jupiter', 'saturn'] as const; export type Planet = typeof PLANETS[number];
function round(k: string, d: number): [number, number, number] {
  const t = d / 36525, w = WAY[k], [a, e, i, l, p, n] = [0, 1, 2, 3, 4, 5].map(j => w[j] + w[j + 6] * t), m = turn(l - p + 180) - 180; let q = m + e / RAD * s(m); for (let j = 0; j < 8; j++) q -= (q - e / RAD * s(q) - m) / (1 - e * c(q));
  const x = a * (c(q) - e), y = a * Math.sqrt(1 - e * e) * s(q), o = p - n; return [(c(o) * c(n) - s(o) * s(n) * c(i)) * x + (-s(o) * c(n) - c(o) * s(n) * c(i)) * y, (c(o) * s(n) + s(o) * c(n) * c(i)) * x + (-s(o) * s(n) + c(o) * c(n) * c(i)) * y, s(o) * s(i) * x + c(o) * s(i) * y];
}
/** `away` = how far from the sun it looks, in degrees: under 12 it drowns in the sun's light. */
export function planet(k: Planet, ms: number): Spot & { away: number } {
  const d = days(ms), p = round(k, d), g = round('earth', d), x = p[0] - g[0], y = p[1] - g[1], z = p[2] - g[2], lon = turn(Math.atan2(y, x) / RAD + 0.0000382 * d), lat = Math.atan2(z, Math.hypot(x, y)) / RAD; const l = sunLongitude(ms); return { ...fromEcliptic(lon, lat, d), away: Math.acos(Math.max(-1, Math.min(1, c(lat) * c(lon - l)))) / RAD };
}
export const between = (a: Spot, b: Spot) => Math.acos(Math.max(-1, Math.min(1, s(a.de) * s(b.de) + c(a.de) * c(b.de) * c(a.ra - b.ra)))) / RAD;
