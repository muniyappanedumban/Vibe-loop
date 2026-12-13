// City view (maps, off): the map maths. A place stays where it is when the map moves; nothing is drawn for an absurd view.
import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { pan, pinAt, pinsIn, tilesFor, tileUrl, unworld, world, zoomBy, Z_MAX, Z_MIN } from '../src/lib/cityMap.ts';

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
test('the screen asks the server, shows the credit, and never asks for the phone position', () => {
  const s = readFileSync(new URL('../src/screens/CityMap.tsx', import.meta.url), 'utf8');
  assert.ok(s.includes('/travel/map') && s.includes('credit') && s.includes("useTravelOn('travelMap'"));
  assert.ok(!/expo-location|getCurrentPosition|maplibre/i.test(s));
});
test('a place from the map goes to a chat as a place card, only when the server says it may', () => {
  const m = readFileSync(new URL('../src/screens/CityMap.tsx', import.meta.url), 'utf8'), c = readFileSync(new URL('../src/chat/screens/Chats.tsx', import.meta.url), 'utf8');
  assert.ok(m.includes("info.sendPlace ?") && m.includes("navigate('ShareToChat', { type: 'place'"));
  assert.ok(c.includes('tok.place(place.lat, place.lng'));
});
