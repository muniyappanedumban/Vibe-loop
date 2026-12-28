// City view (maps, off): the map maths. A place stays where it is when the map moves; nothing is drawn for an absurd view.
import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { emptyKey, groundLines, pan, pinShadow, skyLayers, pinAt, pinsIn, tilesFor, tileUrl, unworld, world, zoomBy, Z_MAX, Z_MIN } from '../src/lib/cityMap.ts';

const chennai = { lat: 13.0827, lng: 80.2707 };
test('world and back give the same place', () => { const w = world(chennai, 12), b = unworld(w.x, w.y, 12); assert.ok(Math.abs(b.lat - chennai.lat) < 1e-6 && Math.abs(b.lng - chennai.lng) < 1e-6); });
test('the middle of the map is the middle of the view', () => assert.deepEqual(pinAt(chennai, chennai, 12, 360, 600), { left: 180, top: 300 }));
test('dragging right moves the middle west, and the pin follows the finger', () => {
  const mid = pan(chennai, 12, 50, -20); assert.ok(mid.lng < chennai.lng && mid.lat < chennai.lat);
  const p = pinAt(chennai, mid, 12, 360, 600); assert.ok(Math.abs(p.left - 230) < 0.01 && Math.abs(p.top - 280) < 0.01);
});
test('tiles cover the view, carry the right address, and stop at the limit', () => {
  const t = tilesFor(chennai, 12, 360, 600); assert.ok(t.length >= 6 && t.length <= 12);
  assert.ok(t.some(x => x.left <= 0 && x.top <= 0) && t.every(x => x.z === 12 && x.x >= 0 && x.x < 4096 && x.y >= 0 && x.y < 4096));
  assert.equal(tileUrl('https://m.example/{z}/{x}/{y}.png', { z: 12, x: 2961, y: 1900, left: 0, top: 0 }), 'https://m.example/12/2961/1900.png');
  assert.deepEqual(tilesFor(chennai, 12, 9000, 9000), []);
});
test('zoom stays inside its range', () => { assert.equal(zoomBy(Z_MAX, 1), Z_MAX); assert.equal(zoomBy(Z_MIN, -1), Z_MIN); assert.equal(zoomBy(12, 1), 13); });
test('only pins inside the view, nearest first, capped', () => {
  const mk = (id: string, dLat: number) => ({ id, name: id, kind: 'cafe', hours: '', phone: '', site: '', lat: chennai.lat + dLat, lng: chennai.lng });
  const got = pinsIn([mk('far', 5), mk('b', 0.01), mk('a', 0.001)], chennai, 12, 360, 600);
  assert.deepEqual(got.map(p => p.i.id), ['a', 'b']);
  assert.equal(pinsIn(Array.from({ length: 80 }, (_, k) => mk(`p${k}`, k * 1e-5)), chennai, 12, 360, 600).length, 40);
});
test('the screen asks the server, shows the credit, and asks for the phone position only on the Near me button (owner 13 Dec)', () => {
  const s = readFileSync(new URL('../src/screens/CityMap.tsx', import.meta.url), 'utf8');
  assert.ok(s.includes('/travel/map') && s.includes('credit') && s.includes("useTravelOn('travelMap'"));
  assert.ok(!/maplibre/i.test(s)); assert.equal(s.split('expo-location').length - 1, 1); assert.ok(s.indexOf('expo-location') > s.indexOf('const toMe'));   // nothing asks on opening the map
  assert.ok(!/useEffect\([^)]*toMe/.test(s) && !/Background|watchPosition/.test(s));
});
test('a place from the map goes to a chat as a place card, only when the server says it may', () => {
  const m = readFileSync(new URL('../src/screens/CityMap.tsx', import.meta.url), 'utf8'), c = readFileSync(new URL('../src/chat/screens/Chats.tsx', import.meta.url), 'utf8');
  assert.ok(m.includes("info.sendPlace && !isGoal ?") && m.includes("navigate('ShareToChat', { type: 'place'"));
  assert.ok(c.includes('tok.place(place.lat, place.lng'));
});

test('VibeMap offline: the pictures of a pack, its folder and which saved city holds a picture', async () => {
  const M = await import('../src/lib/cityMap.ts');
  const zooms = [{ z: 10, x0: 729, x1: 729, y0: 484, y1: 485 }, { z: 11, x0: 1458, x1: 1459, y0: 968, y1: 970 }];
  const all = M.packTiles(zooms); assert.equal(all.length, 2 + 6); assert.deepEqual(all[0], { z: 10, x: 729, y: 484 });
  assert.deepEqual(M.packTiles(zooms, 5), [], 'over the limit: none'); assert.deepEqual(M.packTiles([{ z: 10, x0: 5, x1: 4, y0: 0, y1: 0 }]), []);
  assert.equal(M.tileName({ z: 11, x: 1458, y: 969 }), '11_1458_969');
  assert.equal(M.areaDir('Fort Kochi'), 'fort-kochi'); assert.equal(M.areaDir('../../etc'), 'etc'); assert.match(M.areaDir('कोच्चि'), /^city-[a-z0-9]+$/); assert.notEqual(M.areaDir('कोच्चि'), M.areaDir('दिल्ली'));
  const saved = [{ area: 'Testpur', at: 1, count: 8, mid: { lat: 9.96, lng: 76.24 }, credit: '', zooms, places: [{ id: 'p1', name: 'Sunset View', kind: 'viewpoint', lat: 9.96, lng: 76.24 }] as any }];
  assert.equal(M.holderOf(saved, { z: 11, x: 1459, y: 970 })?.area, 'Testpur'); assert.equal(M.holderOf(saved, { z: 12, x: 1459, y: 970 }), null); assert.equal(M.holderOf(saved, { z: 11, x: 1460, y: 970 }), null);
  assert.equal(M.savedPlacesNear(saved, { lat: 9.97, lng: 76.25 }).length, 1); assert.equal(M.savedPlacesNear(saved, { lat: 28.6, lng: 77.2 }).length, 0);
  assert.equal(M.packMb(10), 1); assert.equal(M.packMb(800), 16);
  assert.equal(M.saveFailed(0, 100), false); assert.equal(M.saveFailed(5, 100), false); assert.equal(M.saveFailed(6, 100), true); assert.equal(M.saveFailed(0, 0), true);
});

test('VibeMap offline: "Save again" keeps the old map until the new one is complete', async () => {
  const { readFileSync } = await import('node:fs'); const s = readFileSync(new URL('../src/lib/offlineMap.ts', import.meta.url), 'utf8');
  const fail = s.indexOf('if (stopped() || saveFailed('), swap = s.indexOf('F.moveAsync({ from: d, to: home })');
  assert.ok(s.includes(".replace(/\\/$/, '.new/')") && fail > 0 && swap > fail, 'the old folder is replaced only after the failure check');
  assert.ok(!/const d = dir\(area\); await F\.deleteAsync\(d/.test(s));
});

test('ads: the circle fits the box at every admin radius, and never asks for location', async () => {
  const { fitCircle, Z_MIN, Z_MAX } = await import('../src/lib/cityMap');
  for (const km of [1, 2, 10, 50, 100]) { const f = fitCircle({ lat: 11.0, lng: 76.96 }, km, 180); assert.ok(f.z >= Z_MIN && f.z <= Z_MAX); assert.ok(f.r * 2 <= 180 * 0.8 + 0.01, `${km} km`); assert.ok(km > 2 ? f.r * 2 > 180 * 0.35 : f.r > 0); }
  assert.ok(fitCircle({ lat: 11, lng: 77 }, 1, 180).z > fitCircle({ lat: 11, lng: 77 }, 100, 180).z);
  const { readFileSync } = await import('node:fs'); const src = readFileSync(new URL('../src/components/RadiusMap.tsx', import.meta.url), 'utf8');
  assert.doesNotMatch(src, /expo-location|getCurrentPosition/); assert.match(src, /if \(!bg\?\.url\) return null/);
});

test('near me: chips only when the server lists groups, and the place of the person only moves the map', async () => {
  const { nearLayer, NEAR_ICON } = await import('../src/lib/cityMap'); const { readFileSync } = await import('node:fs');
  assert.equal(nearLayer('food'), 'near:food'); for (const k of ['food', 'shops', 'fuel', 'money', 'health', 'views']) assert.ok(NEAR_ICON[k], k);
  const src = readFileSync(new URL('../src/screens/CityMap.tsx', import.meta.url), 'utf8');
  assert.match(src, /groups\.length && !off \?/);      /* one row of groups since 14 Dec */ assert.match(src, /askPlace\(Location\)/); assert.doesNotMatch(src, /requestBackgroundPermissionsAsync|watchPositionAsync/);
  assert.doesNotMatch(src.split('const toMe')[1].split('finally')[0], /call\(|AsyncStorage|setItem/);      // the fix is not sent or kept by this button
});

test('place reviews: only customers own, an empty place says so, and the card shows them only when the switch is on', async () => {
  const { starLine } = await import('../src/lib/cityMap');
  assert.equal(starLine(null, 0), 'No reviews yet. Be the first.'); assert.equal(starLine(4, 1), '4.0 of 5 · 1 review by LoopVib people'); assert.equal(starLine(3.46, 12), '3.5 of 5 · 12 reviews by LoopVib people');
  const fs = await import('node:fs'); const scr = fs.readFileSync(new URL('../src/screens/CityMap.tsx', import.meta.url), 'utf8'); const box = fs.readFileSync(new URL('../src/components/PlaceReviews.tsx', import.meta.url), 'utf8');
  assert.match(scr, /info\.reviews && !isGoal \? <PlaceReviews/); assert.doesNotMatch(box, /google/i); assert.match(box, /maxLength=\{500\}/);
});

test('road alerts: a group of their own with a line that says the data is incomplete', async () => {
  const { NEAR_ICON, nearLayer } = await import('../src/lib/cityMap'); assert.equal(NEAR_ICON.road, 'flag'); assert.equal(nearLayer('road'), 'near:road');
  const fs = await import('node:fs'); const scr = fs.readFileSync(new URL('../src/screens/CityMap.tsx', import.meta.url), 'utf8');
  assert.match(scr, /layer === nearLayer\('road'\) \? \$t\("app\.screens\.CityMap\.road_note"/); assert.doesNotMatch(scr, /live traffic|speed limit/i);
});

import { findable as vFindable, villageLine as vLine } from '../src/lib/cityMap.ts';
test('find a town or village: 2 to 60 letters, and a line that leaves out what is missing', () => {
  assert.equal(vFindable(' a '), false); assert.equal(vFindable('ab'), true); assert.equal(vFindable('x'.repeat(61)), false);
  assert.equal(vLine({ name: 'A', district: 'Ernakulam', state: 'Kerala', pin: '682001', lat: 1, lng: 2 }), 'Ernakulam · Kerala · 682001');
  assert.equal(vLine({ name: 'A', district: '', state: 'Kerala', pin: '682001', lat: 1, lng: 2 }), 'Kerala · 682001');
});

import { addReady, fixReady } from '../src/lib/cityMap.ts';
test('add a place needs a name and a kind; a mistake needs a few words; the page says staff check first', () => {
  assert.equal(addReady('A', 'shop'), false); assert.equal(addReady('Biju Tea', ''), false); assert.equal(addReady('Biju Tea', 'tea_stall'), true);
  assert.equal(fixReady('no'), false); assert.equal(fixReady('closed for good'), true);
  const s = readFileSync(new URL('../src/components/PlaceSuggest.tsx', import.meta.url), 'utf8');
  assert.match(s, /after they check it/); assert.doesNotMatch(s, /requestForegroundPermissions|getCurrentPosition/);      // the map's middle, never the phone's place
});

import { withSeen, seenFrom, SEEN_MAX } from '../src/lib/cityMap.ts';
test('places looked at before: newest first, once each, 30 at most, a broken list is empty, and the list never leaves the phone', () => {
  const p = (i: number) => ({ id: `p${i}`, name: `Place ${i}`, kind: 'cafe', lat: 9, lng: 76 });
  let l = withSeen([], p(1), 1); l = withSeen(l, p(2), 2); l = withSeen(l, p(1), 3); assert.deepEqual(l.map(x => x.id), ['p1', 'p2']); assert.equal(l[0].at, 3);
  for (let i = 0; i < 40; i++) l = withSeen(l, p(i + 10), i); assert.equal(l.length, SEEN_MAX);
  assert.deepEqual(seenFrom('{bad'), []); assert.deepEqual(seenFrom('[{"id":1}]'), []); assert.equal(seenFrom(JSON.stringify(l)).length, SEEN_MAX);
  const s = readFileSync(new URL('../src/lib/placeHistory.ts', import.meta.url), 'utf8'); assert.doesNotMatch(s, /call\(|fetch\(/);
});

test('the way to a place asked for elsewhere opens this map on it; it can be a home, so it is not saved, sent, reviewed or kept', () => {
  const m = readFileSync(new URL('../src/screens/CityMap.tsx', import.meta.url), 'utf8');
  assert.match(m, /route\?\.params\?\.routeTo/); for (const x of ['canSave && !isGoal', 'info.sendPlace && !isGoal', 'info.reviews && !isGoal']) assert.ok(m.includes(x), x); });

test('the drawn ground has a grid line at every tile edge inside the view, and none for an absurd view', () => {
  const mid = { lat: 13.08, lng: 80.27 }; const g = groundLines(mid, 12, 360, 300);
  assert.ok(g.xs.length >= 1 && g.ys.length >= 1); assert.ok(g.xs.every(x => x > 0 && x < 360) && g.ys.every(y => y > 0 && y < 300));
  const t = tilesFor(mid, 12, 360, 300); assert.ok(g.xs.every(x => t.some(q => Math.abs(q.left - x) < 0.11)));
  assert.deepEqual(groundLines(mid, 18, 20000, 20000), { xs: [], ys: [] });
});

import { CLUSTER_FROM, clusterPins, filterName, screenAt, withSaved, withoutSaved, savedFrom, MAX_SAVED_FILTERS } from '../src/lib/cityMap.ts';
test('pins closer than the gap become one group at their mean with a count; far pins stay single; a tap point maps back to a place', () => {
  const pins = [{ i: 'a', left: 100, top: 100 }, { i: 'b', left: 110, top: 104 }, { i: 'c', left: 118, top: 96 }, { i: 'd', left: 300, top: 50 }, { i: 'e', left: 10, top: 290 }];
  const g = clusterPins(pins, 28); assert.equal(g.groups.length, 1); assert.equal(g.groups[0].n, 3); assert.deepEqual(g.single.map(p => p.i), ['d', 'e']);
  assert.ok(Math.abs(g.groups[0].left - 109.33) < 0.1 && Math.abs(g.groups[0].top - 100) < 0.1);
  assert.deepEqual(clusterPins(pins, 1).groups, []); assert.ok(CLUSTER_FROM >= 2);
  const mid = { lat: 13.08, lng: 80.27 }; const at = screenAt(mid, 14, 360, 300, 180, 150); assert.ok(Math.abs(at.lat - mid.lat) < 1e-9 && Math.abs(at.lng - mid.lng) < 1e-9);
  const right = screenAt(mid, 14, 360, 300, 360, 150); assert.ok(right.lng > mid.lng && Math.abs(right.lat - mid.lat) < 1e-9);
});
test('saved filters: named by their own words, no repeat for the same group, oldest out at the limit, removable, and junk in the store is ignored', () => {
  assert.equal(filterName({ km: 5, open: true, fuel: 'petrol' }), '5 km · Open now · Petrol'); assert.equal(filterName({}), '');
  let all = withSaved([], 'near:rental', { km: 5, fuel: 'petrol' }, 1); assert.equal(all.length, 1); assert.equal(all[0].name, '5 km · Petrol');
  all = withSaved(all, 'near:rental', { fuel: 'petrol', km: 5 }, 2); assert.equal(all.length, 1, 'same choice is kept once');
  all = withSaved(all, 'near:charge', { km: 5, fuel: 'petrol' }, 3); assert.equal(all.length, 2); assert.equal(all[1].flt.fuel, undefined, 'fuel is not a charger choice, so it is dropped');
  assert.equal(withSaved(all, 'near:rental', {}, 4).length, 2, 'an empty filter is not saved');
  for (let k = 1; k <= 10; k++) all = withSaved(all, 'near:food', { km: 2, open: k % 2 === 0, h24: k > 5 }, 10 + k);
  assert.ok(all.length <= MAX_SAVED_FILTERS); assert.equal(withoutSaved(all, 'near:charge', { km: 5 }).some(s => s.layer === 'near:charge'), false);
  assert.deepEqual(savedFrom('nonsense'), []); assert.deepEqual(savedFrom(JSON.stringify([{ name: 'x' }, 7, { name: 'ok', layer: 'near:food', flt: { km: 2 }, at: 1 }])).map(s => s.name), ['ok']);
});
test('the VibeMap shows the groups, the saved chips and the settings button only behind their switches', () => {
  const m = readFileSync(new URL('../src/screens/CityMap.tsx', import.meta.url), 'utf8');
  for (const x of ["useSwitch('mapClusters')", "useSwitch('mapSavedFilters')", 'clustersOn && pins.length >= CLUSTER_FROM', 'savedOn ? savedFor(kept2, layer)', 'permGone ? <Btn', 'Linking.openSettings()']) assert.ok(m.includes(x), x);
});


test('an empty map says that the kinds are off when the server says so', () => {
  assert.equal(emptyKey(true), 'no_kinds'); assert.equal(emptyKey(false), 'none_here');
});

test('the photoreal sky is bands inside the plane, fading downward, with a glow and haze', () => {
  for (const dark of [true, false]) {
    const b = skyLayers(dark); assert.equal(b.length, 13);
    for (const x of b) { assert.ok(x.top >= 0 && x.top + x.height <= 0.6, 'inside the upper part'); assert.ok(x.alpha > 0 && x.alpha <= 0.5); assert.match(x.colour, /^#[0-9A-F]{6}$/i); }
    for (let j = 1; j < 6; j++) assert.ok(b[j].alpha < b[j - 1].alpha, 'the sky fades downward');
  }
  const s = pinShadow(20); assert.deepEqual(s, { width: 28, height: 8, radius: 4, alpha: 0.28 });
});
