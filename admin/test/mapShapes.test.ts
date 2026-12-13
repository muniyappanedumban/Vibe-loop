import { test } from 'node:test';
import assert from 'node:assert/strict';
import { areaKm2, contains, INDIA, kmBetween, ringPoints, shapeError, toLatLng, toXY, type Shape } from '../src/mapShapes.ts';

const CHENNAI: [number, number] = [13.0827, 80.2707]; const DHARMAPURI: [number, number] = [12.1211, 78.1582];
const circle: Shape = { type: 'circle', lat: 13.08, lng: 80.27, km: 10 };
const hex: Shape = { type: 'hexagon', lat: 12.12, lng: 78.16, km: 5 };
const poly: Shape = { type: 'polygon', points: [[12.9, 80.1], [12.9, 80.4], [13.2, 80.4], [13.2, 80.1]] };

test('the same answers as the server: who is inside each shape', () => {
  assert.ok(contains(circle, ...CHENNAI) && !contains(circle, ...DHARMAPURI));
  assert.ok(contains(hex, ...DHARMAPURI) && !contains(hex, ...CHENNAI));
  assert.ok(contains(poly, ...CHENNAI) && !contains(poly, 13.3, 80.2));
});
test('a hexagon has six corners at the chosen distance', () => {
  const p = ringPoints(12.12, 78.16, 5); assert.equal(p.length, 6);
  for (const [la, ln] of p) { const d = kmBetween(12.12, 78.16, la, ln); assert.ok(d > 4.8 && d < 5.2, String(d)); }
});
test('areas match the server test', () => {
  assert.ok(areaKm2(circle) > 300 && areaKm2(circle) < 330); assert.ok(areaKm2(hex) > 60 && areaKm2(hex) < 70);
});
test('shapes outside India or without a size are refused', () => {
  assert.equal(shapeError(circle), null); assert.equal(shapeError(hex), null); assert.equal(shapeError(poly), null);
  assert.ok(shapeError({ type: 'circle', lat: 51.5, lng: -0.12, km: 5 }));
  assert.ok(shapeError({ type: 'circle', lat: 13, lng: 80, km: 0 }));
  assert.ok(shapeError({ type: 'hexagon', lat: 13, lng: 80, km: 9999 }));
  assert.ok(shapeError({ type: 'polygon', points: [[13, 80], [13, 81]] }));
});
test('a click on the map turns back into the same place', () => {
  const [x, y] = toXY(INDIA, ...CHENNAI); const [la, ln] = toLatLng(INDIA, x, y);
  assert.ok(Math.abs(la - CHENNAI[0]) < 1e-4 && Math.abs(ln - CHENNAI[1]) < 1e-4);
});

import { bubble, STATE_AT, inIndia } from '../src/mapShapes.ts';
test('every state marker is inside India, and bigger totals draw bigger', () => {
  for (const [k, [la, ln]] of Object.entries(STATE_AT)) assert.ok(inIndia(la, ln), k);
  assert.ok(bubble(100, 1000) < bubble(1000, 1000)); assert.equal(bubble(0, 0), 6); assert.equal(bubble(1000, 1000), 34);
});

import { tilesFor, tilesOn, tileUrl, tileUrlError, W as MW, H as MH } from '../src/mapShapes.ts';
test('map tiles cover the whole view and line up edge to edge', () => {
  const t = tilesFor(INDIA); assert.ok(t.length > 0 && t.length <= 60);
  assert.ok(Math.min(...t.map(x => x.left)) <= 0 && Math.max(...t.map(x => x.left + x.size)) >= MW);
  assert.ok(Math.min(...t.map(x => x.top)) <= 0 && Math.max(...t.map(x => x.top + x.size)) >= MH);
  const [a, b] = t.filter(x => x.y === t[0].y).sort((p, q) => p.x - q.x); assert.ok(Math.abs(a.left + a.size - b.left) < 1e-6);
});
test('Chennai falls in the tile the standard tile scheme says', () => {
  const v = { lat: 13.0827, lng: 80.2707, span: 0.35 }; const t = tilesFor(v); const z = t[0].z; const n = 2 ** z;
  const x = Math.floor((80.2707 + 180) / 360 * n); const la = 13.0827 * Math.PI / 180; const y = Math.floor((1 - Math.log(Math.tan(la) + 1 / Math.cos(la)) / Math.PI) / 2 * n);
  const mid = t.find(q => q.left <= MW / 2 && q.left + q.size > MW / 2 && q.top <= MH / 2 && q.top + q.size > MH / 2)!;
  assert.deepEqual([mid.x, mid.y], [x, y]);
});
test('the map address must be https and name the tile; off until both are right', () => {
  assert.ok(tileUrlError('http://x/{z}/{x}/{y}.png')); assert.ok(tileUrlError('https://x/tiles.png')); assert.ok(tileUrlError('javascript:alert(1)//{z}{x}{y}'));
  assert.equal(tileUrlError('https://maps.example/{z}/{x}/{y}.png'), null);
  assert.equal(tileUrl('https://maps.example/{z}/{x}/{y}.png', { z: 5, x: 22, y: 14, left: 0, top: 0, size: 1 }), 'https://maps.example/5/22/14.png');
  assert.ok(!tilesOn(null) && !tilesOn({ on: true }) && !tilesOn({ on: false, url: 'https://maps.example/{z}/{x}/{y}.png' }) && tilesOn({ on: true, url: 'https://maps.example/{z}/{x}/{y}.png' }));
});
