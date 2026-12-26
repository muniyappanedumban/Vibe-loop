import test from 'node:test'; import assert from 'node:assert/strict'; import fs from 'node:fs'; import os from 'node:os'; import path from 'node:path';
import { untr } from './untr';
import * as __fs from 'node:fs';
const __RFS = (path: Parameters<typeof __fs.readFileSync>[0], _enc?: unknown) => untr(String(__fs.readFileSync(path, 'utf8')));   // English text whether or not extract-strings ran
const src = `import { date } from ${JSON.stringify(new URL('../src/lib/locale.ts', import.meta.url).href)};\n` + __RFS('src/lib/travel.ts', 'utf8').replace(/^import.*$/gm, '').split('export const useTravel')[0] + 'export const ' + __RFS('src/lib/travel.ts', 'utf8').split('export const mapLink')[1].replace(/^/, 'mapLink');
const dir = fs.mkdtempSync(path.join(os.tmpdir(), 'vl-travel-'));   // the system temp folder, so it runs on Linux CI too (was a fixed macOS path)
const f = path.join(dir, `travel-${process.pid}.ts`); fs.writeFileSync(f, src); const T = await import(f); fs.rmSync(dir, { recursive: true, force: true });

test('off unless the admin sent true; one side can be shut; 360 works alone', () => {
  assert.equal(T.adminOpen({}, 'travelFood', 'glow'), false);
  assert.equal(T.adminOpen({ travelFood: true }, 'travelFood', 'glow'), false);
  assert.equal(T.adminOpen({ travel: true, travelFood: true }, 'travelFood', 'glow'), true);
  assert.equal(T.adminOpen({ travel: true, travelFood: true, 'hush.travelFood': false }, 'travelFood', 'hush'), false);
  assert.equal(T.adminOpen({ view360: true }, 'view360', 'hush'), true);
});
test('then the person decides; a switch the server does not list is off', () => {
  const m = { glow: [{ key: 'travel', title: '', on: false }, { key: 'travelFood', title: '', on: true }, { key: 'view360', title: '', on: true }], hush: [] };
  assert.equal(T.ownOpen(m, 'travelFood', 'glow'), false); assert.equal(T.ownOpen(m, 'view360', 'glow'), true);
  assert.equal(T.ownOpen(m, 'view360', 'hush'), false); assert.equal(T.ownOpen(null, 'travel', 'glow'), false);
});
test('only a picture twice as wide as high is a full turn; distances read well', () => {
  assert.equal(T.isFullTurn(4096, 2048), true); assert.equal(T.isFullTurn(1920, 1080), false); assert.equal(T.isFullTurn(400, 200), false); assert.equal(T.isFullTurn(0, 0), false);
  assert.equal(T.far(0.42), '420 m'); assert.equal(T.far(0.001), '10 m'); assert.equal(T.far(0.999), '1000 m'); assert.equal(T.far(1.26), '1.3 km'); assert.equal(T.far(), '');
  const [n, e] = T.spread(10, 76, [{ lat: 10.01, lng: 76 }, { lat: 10, lng: 76.005 }]); assert.ok(n.y === -1 && Math.abs(n.x) < 1e-9 && e.x > 0 && e.x < 1);
});
test('360 never opens a picture its author changed: what they hid stays hidden', () => {
  for (const m of [null, undefined, {}, 'none', [], { speed: 1, captions: [], trimStart: 0 }, { render: 'done', renderedAt: 5 }]) assert.equal(T.untouched(m), true, JSON.stringify(m));
  for (const m of [{ crop: { x: 0.2 } }, { trimStart: 3 }, { speed: 2 }, { captions: [{ at: 1 }] }, [{ id: 1 }], 'noir', { filter: 'warm' }]) assert.equal(T.untouched(null, m), false, JSON.stringify(m));
  // every place that offers it asks first
  for (const f of ['screens/PostMedia.tsx', 'screens/Social.tsx', 'components/VideoClip.tsx', 'components/MediaViewer.tsx', 'chat/media.tsx']) for (const l of fs.readFileSync('src/' + f, 'utf8').split('\n')) if (l.includes('<Look360')) assert.match(l, /untouched\(/, f);
});

test('trips: a route only between places, costs add up, days follow the first one', () => {
  const at = (lat: number) => ({ place: { lat, lng: 76 } });
  assert.equal(T.routeLink([at(1), {}]), null); assert.equal(T.routeLink([at(1), {}, at(2)]), 'https://www.google.com/maps/dir/?api=1&origin=1,76&destination=2,76');
  assert.match(T.routeLink([at(1), at(2), at(3)]), /waypoints=2%2C76$/);
  assert.equal(T.tripCost([{ items: [{ cost: 200 }, {}] }, { items: [{ cost: 50 }] }]), 250);
  assert.match(T.tripDay('2027-01-30', 2), /1 Feb/); assert.equal(T.tripDay(null, 0), '');
});

test('open now: only hours that can be read for sure', () => {
  const at = (iso: string) => new Date(`${iso}+05:30`);   // 2027-01-30 is a Saturday
  assert.equal(T.isOpen('24/7', at('2027-01-30T03:00')), true); assert.equal(T.isOpen('', at('2027-01-30T03:00')), null); assert.equal(T.isOpen('sunrise-sunset', at('2027-01-30T12:00')), null);
  const h = 'Mo-Sa 09:00-13:00, 15:00-18:00; Su off';
  assert.equal(T.isOpen(h, at('2027-01-30T12:59')), true); assert.equal(T.isOpen(h, at('2027-01-30T13:00')), false); assert.equal(T.isOpen(h, at('2027-01-31T10:00')), false);
  assert.equal(T.isOpen('Fr 18:00-02:00', at('2027-01-30T01:30')), true); assert.equal(T.isOpen('Fr 18:00-02:00', at('2027-01-30T02:00')), false);
  assert.equal(T.isOpen('Fr-Su 08:00-20:00', at('2027-01-31T09:00')), true); assert.equal(T.isOpen('Mo 08:00-20:00', at('2027-01-30T09:00')), false);
});
