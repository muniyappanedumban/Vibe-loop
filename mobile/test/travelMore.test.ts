// Owner yes 14 Dec (TRAVEL_14DEC 2-7): rental, chargers, one filter, the emergency page, the map's own name.
import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { filterFor, filterOn, filterParts, filterQuery, mapName, moreLines } from '../src/lib/cityMap.ts';
import { NUMBERS, clean, keptFrom, tel, withBuiltIn } from '../src/lib/emergency.ts';

const src = (f: string) => readFileSync(new URL('../' + f, import.meta.url), 'utf8');

test('a missing detail reads "not known"; rent is never made up', () => {
  assert.deepEqual(moreLines('motorcycle_rental', { wheels: [2], fuel: ['petrol'], rent: 'Rs 500 a day' }), ['Vehicles: 2 wheeler', 'Fuel: Petrol', 'Rent: Rs 500 a day · pay at the shop']);
  assert.deepEqual(moreLines('car_rental'), ['Vehicles: not known', 'Fuel: not known', 'Rent: not known. Ask the shop.']);
  const ch = moreLines('charging_station', { plugs: ['ccs2', 'type2'] }); assert.equal(ch[1], 'Plugs: CCS2, Type 2'); assert.equal(ch[0], 'Vehicles: not known'); assert.match(ch[2], /can't tell if a charger is free/);
  assert.deepEqual(moreLines('restaurant', { wheels: [2] }), []);
});
test('the filter: only the choices that belong to the group, and the query the server reads', () => {
  assert.equal(filterOn({}), false); assert.equal(filterQuery({}), '');
  assert.equal(filterQuery({ km: 5, open: true, wheels: 2, plug: 'ccs2', rent: true }), '&km=5&open=true&wheels=2&plug=ccs2&rent=true');
  assert.deepEqual(filterParts('near:charge'), { ok: true, vehicle: true, fuel: false, plug: true, rent: false });
  assert.equal(filterParts('places').ok, false); assert.equal(filterParts('near:road').ok, false);
  assert.deepEqual(JSON.parse(JSON.stringify(filterFor({ km: 5, plug: 'ccs2', wheels: 4 }, 'near:rental'))), { km: 5, wheels: 4 });
  assert.deepEqual(filterFor({ km: 5 }, 'places'), {});
});
test('emergency numbers: seven kept in the app, 112 always first, only real numbers kept', () => {
  assert.deepEqual(NUMBERS.map(x => x.n), ['112', '108', '101', '181', '1033', '1363', '1098']);
  assert.deepEqual(clean([{ n: '1077', name: 'Disaster help' }, { n: 'call', name: 'x' }, { n: '12', name: 'short' }, null]), [{ n: '1077', name: 'Disaster help' }]);
  assert.equal(withBuiltIn([{ n: '108', name: 'Ambulance' }])[0].n, '112'); assert.equal(withBuiltIn([]).length, 7);
  assert.equal(keptFrom('not json').numbers.length, 7); assert.equal(keptFrom(null).numbers[0].n, '112'); assert.equal(tel('1 0 8'), 'tel:108');
});
test('the emergency page works without Places and travel, and opens offline from the phone', () => {
  assert.match(src('src/lib/travel.ts'), /const ALONE = new Set\(\['view360', 'travelEmergency'\]\)/);
  const e = src('src/screens/Emergency.tsx'); assert.match(e, /loadKept\(\)\.then\(k => \{ setKept\(k\);/); assert.match(e, /placed \? clean\(a\.state\) : was\.state/); assert.match(e, /adminOpen\(s\.cfg\.features as any, 'travelEmergency', side\)/);
  assert.match(src('src/lib/sectionSwitches.ts'), /Emergency: 'travelEmergency'/);
});
test('the map carries its own name; the data credit is one tap away and has no switch', () => {
  assert.equal(mapName(null), 'VibeMap'); assert.equal(mapName({ mapName: ' Our Map ' }), 'Our Map');
  const m = src('src/screens/CityMap.tsx'); assert.match(m, /\{mapName\(info\)\}/); assert.match(m, /accessibilityLabel=\{\$t\("app\.screens\.CityMap\.credit", "Map data credit"\)\}/);
  assert.match(m, /credit && creditOpen/); assert.doesNotMatch(m, /creditOff|hideCredit/);
});
test('travel home: each button has a place to go, and a link can only open a layer this person has', async () => {
  const { homeTarget, startLayer, browseUrl, crumbLine } = await import('../src/lib/cityMap.ts');
  assert.deepEqual(homeTarget('emergency', 'glow'), { route: 'Emergency', params: { side: 'glow' } });
  assert.deepEqual(homeTarget('fuel', 'hush'), { route: 'CityMap', params: { side: 'hush', layer: 'near:fuel' } });
  assert.deepEqual(homeTarget('travelBus', 'glow').params, { side: 'glow', layer: 'travelBus' });
  const info = { layers: ['travelBus'], near: [{ key: 'fuel' }], more: [{ key: 'rental' }] };
  assert.equal(startLayer('near:rental', info), 'near:rental'); assert.equal(startLayer('near:night', info), null); assert.equal(startLayer(undefined, info), null); assert.equal(startLayer('travelBus', info), 'travelBus');
  assert.equal(browseUrl('glow', {}), '/travel/browse?side=glow'); assert.equal(browseUrl('glow', { state: { code: 'KL', name: 'Kerala' } }), '/travel/browse?side=glow&state=KL');
  assert.equal(browseUrl('glow', { state: { code: 'KL', name: 'Kerala' }, district: { id: 'KL:kochi', name: 'Kochi' } }), '/travel/browse?side=glow&district=KL%3Akochi');
  assert.equal(crumbLine({ state: { code: 'KL', name: 'Kerala' } }), 'All India › Kerala');
  const h = src('src/screens/TravelHome.tsx'); assert.doesNotMatch(h, /expo-location|requestForegroundPermissions/);      // never asks for the person's place
});
test('the chosen group leads the one-row list', async () => {
  const { activeFirst } = await import('../src/lib/cityMap.ts'); const g = [{ key: 'food' }, { key: 'fuel' }, { key: 'rental' }];
  assert.deepEqual(activeFirst(g, 'near:rental').map(x => x.key), ['rental', 'food', 'fuel']); assert.deepEqual(activeFirst(g, 'places').map(x => x.key), ['food', 'fuel', 'rental']);
});

test('3D look: behind its own answer from the server, a bigger plane when tilted, pins turned back', async () => {
  const { plane, TILT } = await import('../src/lib/cityMap.ts');
  assert.deepEqual(plane(360, 420, false), { w: 360, h: 420, left: 0, top: 0 });
  const p = plane(360, 420, true);
  assert.ok(p.w > 360 && p.h > 420 && p.left < 0 && p.top < 0 && Math.abs(p.left * 2 + p.w - 360) <= 1);      // centred, and wider than the window on both sides
  const src = readFileSync(new URL('../src/screens/CityMap.tsx', import.meta.url), 'utf8');
  assert.match(src, /const up = tilt && !!info\?\.tilt;/);                    // the button and the tilt need the server's yes
  assert.match(src, /\{info\.tilt \? <Pressable onPress=\{\(\) => setTilt\(!tilt\)\}/);
  assert.match(src, /rotateX: `-\$\{TILT\.deg\}deg`/);                        // pins stand upright
  assert.ok(TILT.deg > 0 && TILT.deg < 70);
});
