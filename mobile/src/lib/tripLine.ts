// Travel timeline (owner 27 Dec 2026: "this type and other 3 types of travel timeline", with admin control and RAJI): four more kinds of the trip story maker
// (screens/TripStory, features.routeStory OFF; which kinds are offered is the admin's list defaults.travel.routeKinds, which ships with the loop map only).
//   run     every leg on the map, coloured by its month, with the km counting up and the month shown
//   months  one line down the page, a month at a time
//   photos  the stops as photo cards along a line
//   year    one card of totals
// Pure. Only the person's own stops as the server sent them: every km is the straight distance between two stops, the same sum the server sends. Months and
// days are counted in India's time (the app is for India), so a post at 00:10 on the 1st is not counted in the month before.
import { type At, unworld, world } from './cityMap';
import { kmBetween } from './vibeDistance';
export type LineStop = { lat: number; lng: number; place?: string | null; photo?: string | null; at: number; note?: string };
export type LineKind = 'loop' | 'run' | 'months' | 'photos' | 'year';
export const LINE_KINDS: LineKind[] = ['loop', 'run', 'months', 'photos', 'year'];
export const KIND_WORDS: Record<LineKind, { name: string; does: string }> = {
  loop: { name: 'Loop map', does: 'Your route draws itself, stop by stop' },
  run: { name: 'Running map', does: 'Every leg on the map, with the km counting up' },
  months: { name: 'Month by month', does: 'One line down the page, a month at a time' },
  photos: { name: 'Photo line', does: 'Your stops as photo cards along a line' },
  year: { name: 'Summary card', does: 'One card: km, places, days and your longest leg' },
};
/** The kinds this person may pick, in the page's order. Nothing set, or nothing known in the list: the loop map only. */
export const kindsOffered = (list: unknown): LineKind[] => { const ok = Array.isArray(list) ? LINE_KINDS.filter(k => list.includes(k)) : []; return ok.length ? ok : ['loop']; };
export const kindOf = (k: unknown): LineKind => (LINE_KINDS.includes(k as LineKind) ? (k as LineKind) : 'loop');
/** The loop map is one trip (up to 31 days); the four timelines may cover up to a year. */
export const mostDays = (k: LineKind) => (k === 'loop' ? 31 : 366);
const IST = 330, p2 = (n: number) => String(n).padStart(2, '0');
export const ymOf = (at: number, offMin = IST) => { const d = new Date(at + offMin * 60000); return `${d.getUTCFullYear()}-${p2(d.getUTCMonth() + 1)}`; };
export const dayOf = (at: number, offMin = IST) => { const d = new Date(at + offMin * 60000); return `${d.getUTCFullYear()}-${p2(d.getUTCMonth() + 1)}-${p2(d.getUTCDate())}`; };
const MONTHS = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'];
/** "Jul 2026" in English: the fallback and the words for a screen reader's label. The cards say it in the person's language (lib/locale dateIn). */
export function monthWord(ym: string) { const [y, m] = ym.split('-').map(Number); return y && m && m <= 12 ? `${MONTHS[m - 1]} ${y}` : ''; }
/** The middle of that month, to hand to a date helper. */
export const monthAt = (ym: string) => { const [y, m] = ym.split('-').map(Number); return Date.UTC(y || 1970, (m || 1) - 1, 15, 12); };
/** One colour for each month of the year, so a leg says when it was. Chosen to stay apart on a dark sea and on a light map. */
export const MONTH_COLOURS = ['#5EC8FF', '#8F9BFF', '#C58BFF', '#FF8FD0', '#FF7A7A', '#FF9F4A', '#FFD23F', '#B8E04A', '#4FD98A', '#2FD3C4', '#59B6FF', '#E6ECFF'];
export const legColour = (ym: string) => MONTH_COLOURS[(Number(ym.split('-')[1]) || 1) - 1] ?? MONTH_COLOURS[0];
/** Oldest first; two posts of the same minute keep the order they came in. */
export const byTime = <S extends { at: number }>(stops: readonly S[]): S[] => stops.map((s, i) => ({ s, i })).sort((a, b) => a.s.at - b.s.at || a.i - b.i).map(x => x.s);

export type Leg = { km: number; /** km from the first stop to the end of this leg */ upTo: number; /** the month it ended in */ ym: string };
export function legsOf(stops: readonly LineStop[], offMin = IST): Leg[] { let sum = 0; return stops.slice(1).map((s, i) => { const km = kmBetween(stops[i], s); sum += km; return { km, upTo: sum, ym: ymOf(s.at, offMin) }; }); }
/** Where the marker is when u (0 to 1) of the whole way is done: the leg, the spot, the km behind it and the month. */
export function runAt(stops: readonly LineStop[], legs: readonly Leg[], u: number, offMin = IST): { leg: number; lat: number; lng: number; km: number; ym: string } | null {
  if (!stops.length) return null; const total = legs.length ? legs[legs.length - 1].upTo : 0, first = { leg: 0, lat: stops[0].lat, lng: stops[0].lng, km: 0, ym: ymOf(stops[0].at, offMin) };
  if (total <= 0 || !(u > 0)) return first; const d = Math.min(1, u) * total; let i = legs.findIndex(l => l.upTo >= d); if (i < 0) i = legs.length - 1;
  const l = legs[i], f = l.km > 0 ? Math.min(1, Math.max(0, (d - (l.upTo - l.km)) / l.km)) : 1, a = stops[i], b = stops[i + 1];
  return { leg: i, lat: a.lat + (b.lat - a.lat) * f, lng: a.lng + (b.lng - a.lng) * f, km: d, ym: l.ym }; }
/** How long the running map takes: long enough to read each stop, never a wait. */
export const runMs = (stops: number) => Math.min(20_000, Math.max(6000, stops * 900));

export type Frame = { z: number; /** how much the map pictures of zoom z are enlarged (1 to 2), so the way fills the picture */ k: number; mid: At; pts: { x: number; y: number }[] };
/** The map that holds every stop inside the free part of a w by h picture (pad: what the words at the top, the sides and the bottom take), in whole zoom steps
    so the admin's map pictures fit under it, then enlarged by k (under 2) until the way fills the free part. Never nearer than a town (z 11): a walk round one block is not shown street by street. */
export function frame(stops: readonly At[], w: number, h: number, pad = { top: 36, side: 36, bottom: 36 }): Frame {
  if (!stops.length) return { z: 4, k: 1, mid: { lat: 22.5, lng: 79 }, pts: [] }; const fw = Math.max(40, w - 2 * pad.side), fh = Math.max(40, h - pad.top - pad.bottom);
  for (let z = 11; ; z--) { const ws = stops.map(s => world(s, z)), xs = ws.map(q => q.x), ys = ws.map(q => q.y), x0 = Math.min(...xs), x1 = Math.max(...xs), y0 = Math.min(...ys), y1 = Math.max(...ys);
    if (z > 2 && (x1 - x0 > fw || y1 - y0 > fh)) continue; const bx = (x0 + x1) / 2, by = (y0 + y1) / 2, cx = w / 2, cy = pad.top + fh / 2;      // the middle of the stops goes to the middle of the free part
    const k = stops.length > 1 ? Math.max(1, Math.min(1.95, fw / Math.max(x1 - x0, 1), fh / Math.max(y1 - y0, 1))) : 1;
    return { z, k, mid: unworld(bx + (w / 2 - cx) / k, by + (h / 2 - cy) / k, z), pts: ws.map(q => ({ x: cx + (q.x - bx) * k, y: cy + (q.y - by) * k })) }; } }
/** With no map under it, the sea gets the lines of the globe (whole degrees, wider apart the farther out), so the route is seen to lie on a map. Where the
    lines cross the picture: xs for the lines of longitude, ys for latitude. */
export function gridOf(f: Frame, w: number, h: number): { step: number; xs: number[]; ys: number[] } { const step = f.z >= 9 ? 0.5 : f.z >= 7 ? 1 : f.z >= 5 ? 2 : 5, c = world(f.mid, f.z), k = f.k;
  const a = unworld(c.x - w / 2 / k, c.y - h / 2 / k, f.z), b = unworld(c.x + w / 2 / k, c.y + h / 2 / k, f.z), xs: number[] = [], ys: number[] = [];
  for (let g = Math.ceil(a.lng / step) * step; g <= b.lng && xs.length < 40; g += step) xs.push((world({ lat: 0, lng: g }, f.z).x - c.x) * k + w / 2);
  for (let g = Math.ceil(b.lat / step) * step; g <= a.lat && ys.length < 40; g += step) ys.push((world({ lat: g, lng: 0 }, f.z).y - c.y) * k + h / 2);
  return { step, xs, ys }; }
/** The place names that fit: each place once, the first and the last stop before the others, none on top of another. */
export function labelsFor(pts: readonly { x: number; y: number }[], stops: readonly LineStop[], w: number, gap = { x: 84, y: 20 }): { i: number; x: number; y: number; text: string }[] {
  const seen = new Set<string>(), out: { i: number; x: number; y: number; text: string }[] = [], order = [0, stops.length - 1, ...stops.map((_s, i) => i)];
  for (const i of order) { const s = stops[i], p = pts[i], text = (s?.place ?? '').trim(); if (!s || !p || !text || seen.has(text.toLowerCase())) continue;
    const x = Math.min(w - 8, Math.max(8, p.x)); if (out.some(o => Math.abs(o.x - x) < gap.x && Math.abs(o.y - p.y) < gap.y)) continue; seen.add(text.toLowerCase()); out.push({ i, x, y: p.y, text }); }
  return out.sort((a, b) => a.i - b.i); }

export type MonthRow = { ym: string; stops: number; km: number; places: string[] };
/** Month by month, oldest first; only months with a stop. A leg counts in the month it ended in. */
export function monthsOf(stops: readonly LineStop[], offMin = IST): MonthRow[] { const st = byTime(stops), legs = legsOf(st, offMin), rows: MonthRow[] = [];
  st.forEach((s, i) => { const ym = ymOf(s.at, offMin); let r = rows[rows.length - 1]; if (!r || r.ym !== ym) { r = { ym, stops: 0, km: 0, places: [] }; rows.push(r); }
    r.stops++; if (i) r.km += legs[i - 1].km; const pl = (s.place ?? '').trim(); if (pl && !r.places.some(q => q.toLowerCase() === pl.toLowerCase())) r.places.push(pl); });
  return rows; }
export type Totals = { km: number; places: number; days: number; months: number; longest: { from: string | null; to: string | null; km: number } | null; busiest: string | null; first: number; last: number };
/** The card of totals. Days: the days with a post on the way, not the days between the first and the last. */
export function totalsOf(stops: readonly LineStop[], offMin = IST): Totals | null { const st = byTime(stops); if (!st.length) return null; const legs = legsOf(st, offMin), rows = monthsOf(st, offMin);
  let longest: Totals['longest'] = null; legs.forEach((l, i) => { if (l.km > 0 && (!longest || l.km > longest.km)) longest = { from: st[i].place ?? null, to: st[i + 1].place ?? null, km: l.km }; });
  const top = [...rows].sort((a, b) => b.km - a.km || b.stops - a.stops)[0];
  return { km: legs.length ? legs[legs.length - 1].upTo : 0, places: new Set(st.map(s => (s.place ?? '').trim().toLowerCase()).filter(Boolean)).size, days: new Set(st.map(s => dayOf(s.at, offMin))).size, months: rows.length,
    longest, busiest: rows.length > 1 ? top.ym : null, first: st[0].at, last: st[st.length - 1].at }; }
