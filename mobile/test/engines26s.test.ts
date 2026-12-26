// 26 Dec 2026: the sky engines. Times are checked against days everyone can look up: an eclipse seen from India, a full moon, sunrise in a few towns, and the evening Jupiter and Saturn stood side by side.
import assert from 'node:assert/strict';
import test from 'node:test';
import { between, crossings, moon, moonDay, moonFace, planet, seen, sun, sunSpot, SUN_EDGE } from '../src/engines/astro.ts';
const IST = (d: string) => Date.parse(d + '+05:30'), hm = (ms: number) => { const t = new Date(ms + 5.5 * 3600_000); return t.getUTCHours() * 60 + t.getUTCMinutes(); }, near = (a: number, b: number, by: number, what = '') => assert.ok(Math.abs(a - b) <= by, `${what} ${a} is not near ${b}`);
const rise = (day: string, lat: number, lon: number) => crossings(t => sun(t, lat, lon).up, IST(day + 'T00:00:00'), SUN_EDGE);
test('the sun: sunrise and sunset in four towns on known days, to three minutes', () => {
  const t: [string, number, number, string, number, number][] = [['Chennai', 13.0827, 80.2707, '2026-06-21', 5 * 60 + 43, 18 * 60 + 37], ['Delhi', 28.6139, 77.209, '2026-12-26', 7 * 60 + 12, 17 * 60 + 32], ['Mumbai', 19.076, 72.8777, '2026-03-20', 6 * 60 + 44, 18 * 60 + 50], ['Kolkata', 22.5726, 88.3639, '2026-09-23', 5 * 60 + 27, 17 * 60 + 33]];
  for (const [n, lat, lon, day, up, down] of t) { const x = rise(day, lat, lon); assert.equal(x.length, 2, n); near(hm(x.find(v => v.rising)!.ms), up, 3, n + ' rise'); near(hm(x.find(v => !v.rising)!.ms), down, 3, n + ' set'); }
});
test('the sun stands over the head at noon in Chennai in late April, and in the south in December', () => {
  let best = { up: 0, dir: 0 }; for (let m = 0; m < 1440; m += 2) { const v = sun(IST('2026-04-24T00:00:00') + m * 60_000, 13.08, 80.27); if (v.up > best.up) best = v; } assert.ok(best.up > 89, String(best.up)); const d = sun(IST('2026-12-21T12:08:00'), 13.08, 80.27); near(d.up, 53.5, 0.7); near(d.dir, 180, 3); assert.ok(sun(IST('2026-12-21T07:30:00'), 13.08, 80.27).dir < 130);
});
test('the moon: new at the eclipse of 22 July 2009 in Patna, when it stood before the sun; full on 1 May 2026 … and half between', () => {
  const e = IST('2009-07-22T06:25:00'), a = sun(e, 25.6, 85.1), b = moon(e, 25.6, 85.1); near(a.up, b.up, 0.5, 'height'); near(a.dir, b.dir, 0.6, 'direction'); assert.ok(moonFace(e).lit < 0.002);
  const full = moonFace(Date.parse('2026-05-01T17:23:00Z')); assert.ok(full.lit > 0.997, String(full.lit)); near(full.age, 0.5, 0.006); const half = moonFace(Date.parse('2026-04-24T02:32:00Z')); near(half.lit, 0.5, 0.02); assert.equal(half.grows, true); assert.equal(moonFace(Date.parse('2026-05-09T21:10:00Z')).grows, false);
});
test('tithi: Diwali is the new moon (30), Buddha Purnima the 15th; the moon goes through all 27 stars in a month', () => {
  assert.equal(moonDay(IST('2026-11-08T18:00:00')).tithi, 30); assert.equal(moonDay(IST('2026-05-01T18:00:00')).tithi, 15); assert.equal(moonDay(IST('2025-10-20T19:00:00')).tithi, 30); const all = new Set<number>(); for (let i = 0; i < 28 * 4; i++) all.add(moonDay(IST('2026-01-01T00:00:00') + i * 6 * 3600_000).nakshatra); assert.equal(all.size, 27);
  assert.equal(moonDay(IST('2026-08-28T02:00:00')).nakshatra >= 21, true, 'Raksha Bandhan 2026: near Shravana or Dhanishta');
});
test('the planets: Jupiter and Saturn side by side on 21 December 2020, Venus before the sun on 6 June 2012, Mars across the sky from the sun in October 2020', () => {
  const g = Date.parse('2020-12-21T18:20:00Z'); assert.ok(between(planet('jupiter', g), planet('saturn', g)) < 0.25, String(between(planet('jupiter', g), planet('saturn', g)))); near(planet('jupiter', g).ra, 302.6, 0.6); near(planet('jupiter', g).de, -20.5, 0.4);
  const v = Date.parse('2012-06-06T01:30:00Z'); assert.ok(between(planet('venus', v), sunSpot(v)) < 0.4); assert.ok(planet('mars', Date.parse('2020-10-13T23:00:00Z')).away > 175); for (let i = 0; i < 400; i += 7) { const t = IST('2026-01-01T00:00:00') + i * 86_400_000; assert.ok(planet('mercury', t).away < 28.5); assert.ok(planet('venus', t).away < 48); }
});
test('a star stands where it should: the Pole star as high as the town lies north, Canopus low in the south from Chennai in January', () => {
  near(seen({ ra: 37.95, de: 89.26 }, IST('2026-01-10T22:00:00'), 28.6, 77.2).up, 28.6, 0.9); const k = seen({ ra: 95.99, de: -52.7 }, IST('2026-01-20T22:35:00'), 13.08, 80.27); near(k.up, 24.2, 0.7); near(k.dir, 180, 4);
});

import { colours, contrast, drops, moonShape, pointOf, skyAt, STATE_POINT, WEATHERS } from '../src/engines/skyRules.ts';
import { calmed, decode, FIGURE_NAME, figureAt, holdAt, holdOf, looking, NAKSHATRAS, nearest, nextShower, onGlass, skyNow, tonight, wayTo } from '../src/engines/starsRules.ts';
import { FIGURES, NAKSHATRA_STARS, STAR_NAMES } from '../src/engines/starData.ts';
test('live sky: words can be read on it at every height of the sun, in every weather', () => {
  for (let up = -90; up <= 90; up += 0.5) for (const r of [true, false]) for (const w of [null, ...WEATHERS]) { const c = colours(up, r, w); assert.ok(contrast(c.ink, c.top) >= 4.5 && contrast(c.ink, c.mid) >= 4.5, `${up} ${w} ${c.top} ${c.mid}`); for (const x of [c.top, c.mid, c.low]) assert.match(x, /^#[0-9A-F]{6}$/); }
  assert.notEqual(colours(4, true).low, colours(4, false).low, 'morning and evening differ'); assert.notDeepEqual(colours(30, true, 'rain'), colours(30, true));
});
test('live sky: a day in Dharmapuri from night to night, the sun from left to right, stars only in the dark and never in the rain', () => {
  const at = pointOf('TN'), day = (h: string, w: any = null) => skyAt(IST('2026-12-26T' + h + ':00'), at, w); assert.deepEqual(['03:00', '06:05', '08:30', '12:10', '16:30', '18:15', '22:00'].map(h => day(h).part), ['night', 'dawn', 'morning', 'noon', 'evening', 'dusk', 'night']);
  const a = day('08:00').sun!, b = day('12:10').sun!, c = day('16:50').sun!; assert.ok(a.x < b.x && b.x < c.x && b.y < a.y && b.y < c.y); assert.equal(day('22:00').sun, null); assert.ok(day('22:00').stars.length > 25); assert.equal(day('12:00').stars.length, 0); assert.equal(day('22:00', 'rain').stars.length, 0); assert.equal(day('08:30', 'storm').sun, null);
  for (const s of day('22:00').stars) assert.ok(s.x >= 0 && s.x <= 1 && s.y >= 0 && s.y <= 1 && s.r > 0); const n = day('10:00').next!; assert.equal(n.what, 'set'); near(hm(n.ms), 18 * 60 + 5, 8); assert.equal(day('20:00').next!.what, 'rise'); assert.ok(day('22:00').moon, 'the moon is nearly full on 24 December 2026');
  assert.equal(Object.keys(STATE_POINT).length, 36); assert.deepEqual(pointOf('zz'), [22, 79]); assert.equal(drops(20).length, 20); assert.deepEqual(drops(5), drops(5)); assert.match(moonShape(10, 0.2, true), /^M 0 -10 A 10 10 0 0 1 0 10 A 6 10 0 0 0 0 -10 Z$/); assert.match(moonShape(10, 0.8, true), /0 0 1 0 -10 Z$/);
});
test('star map: the table is whole: brightest first, every figure and nakshatra has its stars and its names', () => {
  const t = decode(); assert.ok(t.length > 700); assert.ok(Math.abs(t[0].ra - 101.29) < 0.02 && Math.abs(t[0].de + 16.72) < 0.02, 'Sirius'); for (let i = 1; i < t.length; i++) assert.ok(t[i].m >= t[i - 1].m - 0.051); assert.equal(NAKSHATRA_STARS.length, 27); assert.equal(NAKSHATRAS.length, 27); for (const [f, l] of Object.entries(FIGURES)) { assert.ok(FIGURE_NAME[f], f); assert.equal(l.length % 2, 0); for (let i = 0; i < l.length; i += 2) assert.ok(l[i] !== l[i + 1] && between(t[l[i]], t[l[i + 1]]) < 34, f + ' ' + between(t[l[i]], t[l[i + 1]])); }
  for (const k of Object.keys(STAR_NAMES)) assert.ok(t[+k]); assert.equal(STAR_NAMES[0][1], 'Vyadha');
});
test('star map: the phone held to the south and level shows the south; the sensors and the finger agree', () => {
  const h = holdAt(180, 0), p = looking(h); near(p.dir, 180, 0.01); near(p.up, 0, 0.01); const c = onGlass({ up: 0, dir: 180 }, h)!; near(c.x, 0, 1e-9); near(c.y, 0, 1e-9); assert.ok(onGlass({ up: 0, dir: 200 }, h)!.x > 0.3, 'west is on the right when one looks south'); assert.ok(onGlass({ up: 15, dir: 180 }, h)!.y < -0.2, 'higher is higher'); assert.equal(onGlass({ up: 0, dir: 0 }, h), null); near(onGlass({ up: 0, dir: 211 }, h)!.x, 1, 0.03, 'the edge of the glass is half the width away');
  // the phone upright, its back to the south: gravity on +y; the compass sees north (and down) through its back
  const s = holdOf([0, 1, 0], [0, -20, 35])!; near(looking(s).dir, 180, 0.01); near(looking(s).up, 0, 0.01); const up = holdOf([0, 0, -1], [0, 35, 20])!; near(looking(up).up, 90, 0.01, 'lying over one, the glass down'); assert.equal(holdOf([0, 1, 0], [0, 40, 0]), null); const e = holdOf([0, 1, 0], [-35, -20, 0])!; near(looking(e).dir, 90, 0.01, 'to the east');
  for (const [d, u] of [[10, 5], [130, 40], [300, 70]]) { const q = looking(holdAt(d, u)); near(q.dir, d, 1e-6); near(q.up, u, 1e-6); } let v: any = null; for (let i = 0; i < 60; i++) v = calmed(v, [0, 1 + (i % 2) * 0.02, 0]); near(v[1], 1.01, 0.008); assert.deepEqual(wayTo(holdAt(350, 10), { up: 40, dir: 20 }), { side: 30, high: 30 });
});
test('star map: on a December night over Tamil Nadu Orion is up, Jupiter can be found, a tap names Sirius; showers and evenings are told', () => {
  const ms = IST('2026-12-26T22:30:00'), n = skyNow(ms, 11, 78.4); assert.ok(n.dark); assert.ok(n.things.some(t => t.name?.[1] === 'Rohini') && n.lines.some(l => l.fig === 'Ori')); const o = figureAt('Ori', ms, 11, 78.4); assert.ok(o.up > 55, String(o.up)); const sir = n.things.find(t => t.name?.[0] === 'Sirius')!; const h = holdAt(sir.at.dir, sir.at.up); assert.equal(nearest(n.things, h, 0, 0)!.id, sir.id); assert.equal(nearest([], h, 0, 0), null);
  const e = tonight(IST('2026-12-26T17:00:00'), 11, 78.4); assert.ok(e.some(p => p.planet === 'saturn'), e.map(p => p.planet).join()); for (const p of e) assert.ok(p.to > p.from && p.best.up > 8); assert.equal(nextShower(IST('2026-12-26T12:00:00')).id, 'quadrantids'); assert.equal(nextShower(IST('2026-08-01T12:00:00')).id, 'perseids'); assert.ok(!skyNow(IST('2026-12-26T12:00:00'), 11, 78.4).dark);
});
