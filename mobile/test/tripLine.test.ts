// Travel timeline, the pure part: legs, the running marker, the map that holds the stops, the names that fit, months and totals.
import test from 'node:test'; import assert from 'node:assert/strict';
import { pinAt } from '../src/lib/cityMap';
import { KIND_WORDS, LINE_KINDS, byTime, dayOf, frame, gridOf, kindOf, kindsOffered, labelsFor, legColour, legsOf, monthAt, monthWord, monthsOf, mostDays, runAt, runMs, totalsOf, ymOf } from '../src/lib/tripLine';
const IST = (y: number, m: number, d: number, h = 12, min = 0) => Date.UTC(y, m - 1, d, h, min) - 330 * 60000;
const KOCHI = { lat: 9.9312, lng: 76.2673, place: 'Kochi' }, KOZHI = { lat: 11.2588, lng: 75.7804, place: 'Kozhikode' }, KASA = { lat: 12.4996, lng: 74.9869, place: 'Kasaragod' }, MANG = { lat: 12.9141, lng: 74.856, place: 'Mangaluru' };
const trip = [{ ...KOCHI, at: IST(2026, 5, 30) }, { ...KOZHI, at: IST(2026, 6, 2) }, { ...KASA, at: IST(2026, 7, 1, 0, 10) }, { ...MANG, at: IST(2026, 7, 1, 18) }, { ...KOZHI, at: IST(2026, 7, 20) }];
test('kinds: the list the admin gave, in the page order; nothing known means the loop map only', () => {
  assert.deepEqual(LINE_KINDS, ['loop', 'run', 'months', 'photos', 'year']); for (const k of LINE_KINDS) { assert.ok(KIND_WORDS[k].name.length > 3 && KIND_WORDS[k].does.length > 9, k); }
  assert.deepEqual(kindsOffered(['year', 'run', 'nope']), ['run', 'year']); assert.deepEqual(kindsOffered([]), ['loop']); assert.deepEqual(kindsOffered(undefined), ['loop']); assert.deepEqual(kindsOffered('run'), ['loop']);
  assert.equal(kindOf('months'), 'months'); assert.equal(kindOf(undefined), 'loop'); assert.equal(kindOf('x'), 'loop'); assert.equal(mostDays('loop'), 31); assert.equal(mostDays('run'), 366);
});
test('months and days are counted in India time', () => {
  assert.equal(ymOf(IST(2026, 7, 1, 0, 10)), '2026-07'); assert.equal(ymOf(IST(2026, 6, 30, 23, 50)), '2026-06'); assert.equal(dayOf(IST(2026, 7, 1, 0, 10)), '2026-07-01');
  assert.equal(monthWord('2026-07'), 'Jul 2026'); assert.equal(monthWord('bad'), ''); assert.equal(ymOf(monthAt('2026-07')), '2026-07'); assert.equal(ymOf(monthAt('2026-12')), '2026-12');
  assert.notEqual(legColour('2026-06'), legColour('2026-07')); assert.equal(legColour('2025-07'), legColour('2026-07'));
});
test('legs: straight distances that add up, and the marker runs by distance, not by stop', () => {
  const legs = legsOf(trip); assert.equal(legs.length, 4); assert.ok(Math.abs(legs[0].km - 157) < 3, String(legs[0].km)); assert.ok(Math.abs(legs[legs.length - 1].upTo - legs.reduce((n, l) => n + l.km, 0)) < 1e-6);
  assert.deepEqual(legs.map(l => l.ym), ['2026-06', '2026-07', '2026-07', '2026-07']);
  const total = legs[3].upTo, a = runAt(trip, legs, 0)!, z = runAt(trip, legs, 1)!, mid = runAt(trip, legs, (legs[0].km / 2) / total)!;
  assert.deepEqual([a.km, a.leg, a.ym, a.lat], [0, 0, '2026-05', KOCHI.lat]); assert.ok(Math.abs(z.km - total) < 1e-6); assert.equal(z.leg, 3); assert.ok(Math.abs(z.lat - KOZHI.lat) < 1e-6);
  assert.equal(mid.leg, 0); assert.ok(Math.abs(mid.lat - (KOCHI.lat + KOZHI.lat) / 2) < 1e-6); assert.equal(mid.ym, '2026-06'); assert.ok(Math.abs(runAt(trip, legs, 7)!.km - total) < 1e-6);
  let was = -1; for (let i = 0; i <= 50; i++) { const r = runAt(trip, legs, i / 50)!; assert.ok(r.km >= was); was = r.km; }      // the count never goes back
  assert.equal(runAt([], [], 0.5), null); const same = [trip[0], { ...trip[0], at: trip[0].at + 5 }]; assert.equal(runAt(same, legsOf(same), 0.7)!.km, 0);      // two posts in one place: no km, no divide by zero
  assert.equal(runMs(2), 6000); assert.equal(runMs(10), 9000); assert.equal(runMs(90), 20000);
});
test('the map holds every stop clear of the words, and the map pictures of the admin fit under it', () => {
  const w = 360, h = 560, pad = { top: 120, side: 36, bottom: 60 }, f = frame(trip, w, h, pad); assert.ok(Number.isInteger(f.z) && f.z <= 11 && f.z >= 2); assert.ok(f.k >= 1 && f.k < 2);
  const xs0 = f.pts.map(p => p.x), ys0 = f.pts.map(p => p.y); assert.ok(Math.max(...xs0) - Math.min(...xs0) > (w - 2 * pad.side) * 0.5 || Math.max(...ys0) - Math.min(...ys0) > (h - pad.top - pad.bottom) * 0.5, 'the way fills at least half of the free part');
  for (const p of f.pts) { assert.ok(p.x >= pad.side - 0.5 && p.x <= w - pad.side + 0.5, `x ${p.x}`); assert.ok(p.y >= pad.top - 0.5 && p.y <= h - pad.bottom + 0.5, `y ${p.y}`); }
  trip.forEach((s, i) => { const q = pinAt(s, f.mid, f.z, w / f.k, h / f.k); assert.ok(Math.abs(q.left * f.k - f.pts[i].x) < 0.6 && Math.abs(q.top * f.k - f.pts[i].y) < 0.6, 'the stops sit where the map pictures put that place'); });
  const g = gridOf(f, w, h); assert.ok(g.xs.length >= 1 && g.ys.length >= 1 && g.xs.length <= 40); for (const x of g.xs) assert.ok(x >= -0.5 && x <= w + 0.5); for (const y of g.ys) assert.ok(y >= -0.5 && y <= h + 0.5);
  const k75 = pinAt({ lat: 0, lng: Math.round(f.mid.lng / g.step) * g.step }, f.mid, f.z, w / f.k, h / f.k).left * f.k; assert.ok(g.xs.some(x => Math.abs(x - k75) < 0.6), 'a line of the grid lies on its own degree');
  const near = frame(trip, w, h, pad), far = frame([...trip, { lat: 28.61, lng: 77.21 }], w, h, pad); assert.ok(far.z < near.z || (far.z === near.z && far.k < near.k)); assert.equal(frame([KOCHI], w, h).z, 11); assert.equal(frame([KOCHI], w, h).k, 1); assert.deepEqual(frame([], w, h).pts, []);
});
test('place names: each place once, the first and last stop kept, none on top of another', () => {
  const w = 360, f = frame(trip, w, 560, { top: 120, side: 36, bottom: 60 }), L = labelsFor(f.pts, trip, w); const names = L.map(l => l.text);
  assert.equal(new Set(names).size, names.length); assert.ok(names.includes('Kochi') && names.includes('Kozhikode'));
  for (const a of L) for (const b of L) if (a !== b) assert.ok(Math.abs(a.x - b.x) >= 84 || Math.abs(a.y - b.y) >= 20, `${a.text} over ${b.text}`);
  assert.deepEqual(labelsFor(f.pts, trip.map(s => ({ ...s, place: null })), w), []);
});
test('month by month and the card of totals say only what the stops say', () => {
  const rows = monthsOf([...trip].reverse()); assert.deepEqual(rows.map(r => [r.ym, r.stops]), [['2026-05', 1], ['2026-06', 1], ['2026-07', 3]]); assert.equal(rows[0].km, 0); assert.deepEqual(rows[2].places, ['Kasaragod', 'Mangaluru', 'Kozhikode']);
  const legs = legsOf(trip), t = totalsOf(trip)!; assert.ok(Math.abs(rows.reduce((n, r) => n + r.km, 0) - legs[3].upTo) < 1e-6); assert.ok(Math.abs(t.km - legs[3].upTo) < 1e-6);
  assert.deepEqual([t.places, t.days, t.months, t.busiest], [4, 4, 3, '2026-07']); assert.equal(t.longest!.from, 'Mangaluru'); assert.equal(t.longest!.to, 'Kozhikode'); assert.equal(t.first, trip[0].at); assert.equal(t.last, trip[4].at);
  assert.equal(totalsOf([]), null); const one = totalsOf([trip[0]])!; assert.deepEqual([one.km, one.longest, one.busiest, one.places], [0, null, null, 1]);
  assert.deepEqual(byTime([{ at: 2, n: 'b' }, { at: 1, n: 'a' }, { at: 2, n: 'c' }]).map(x => x.n), ['a', 'b', 'c']);
});
test('one maker, five kinds: the picker, the posted Drop and the ground are wired once', async () => {
  const { readFileSync } = await import('node:fs'); const m = readFileSync('src/screens/TripStory.tsx', 'utf8'), s = readFileSync('src/screens/Social.tsx', 'utf8'), c = readFileSync('src/components/TripLine.tsx', 'utf8');
  assert.match(m, /const kinds = kindsOffered\(useConfig\(c => \(c\.cfg as any\)\.defaults\?\.travel\?\.routeKinds\)\)/); assert.match(m, /\{kinds\.length > 1 \? /, 'one kind offered: no picker, the page is as it was');
  assert.match(m, /mode, kind, order, cards, cover/); assert.match(m, /\[days, mode, kind, cards\.join\(\), steps\]/); assert.match(m, /if \(days > mostDays\(k\)\) setDays\(mostDays\(k\)\)/);
  assert.match(m, /\[1, 3, 7, 14, 31, \.\.\.\(kind === 'loop' \? \[\] : \[90, 180, 365\]\)\]/); assert.match(m, /ts && video && kind === 'loop'/, 'the video is the loop map only');
  assert.match(m, /export function TripStoryView\(\{ ts \}: \{ ts: TripStoryData \}\) \{ const k = kindOf\(ts\.kind\); return k === 'loop' \? <TripStoryCard ts=\{ts\} \/> : <TripLineCard ts=\{ts\} kind=\{k\} \/>; \}/);
  assert.match(s, /<TripStoryView ts=\{\(p as any\)\.canvas\.tripStory\} \/>/); assert.ok(!/TripStoryCard/.test(s));
  assert.match(c, /call<\{ tiles: Ground \| null \}>\('GET', '\/map\/ground'\)/); assert.match(c, /ground && f\.z >= Z_MIN \? tilesFor/); assert.match(c, /nf\(done \? ts\.km : r\?\.km \?\? 0\)/, "the end figure is the server's own sum");
  assert.match(c, /if \(still \|\| stops\.length < 2\) \{ setU\(1\); return; \}/, 'Reduce Motion: the running map stands at its end'); assert.ok(!/Math\.random|fetch\(/.test(c));
});
