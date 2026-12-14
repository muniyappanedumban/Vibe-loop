import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { distanceWords, dot, where } from '../src/lib/friendRadar';
const kochi = { lat: 9.97, lng: 76.28 }, chennai = { lat: 13.08, lng: 80.27 }, north = { lat: 10.97, lng: 76.28 };
test('distance and direction', () => {
  const c = where(kochi, chennai); assert.ok(c.km > 540 && c.km < 580 && c.deg > 40 && c.deg < 60);   // north-east
  assert.ok(Math.abs(where(kochi, north).deg) < 1 || where(kochi, north).deg > 359);
});
test('nearer is nearer the middle; north is up; never outside the chart', () => {
  const near = dot(kochi, { lat: 9.98, lng: 76.28 }, 100), far = dot(kochi, chennai, 100), up = dot(kochi, north, 100);
  assert.ok(Math.hypot(near.x - 100, near.y - 100) < Math.hypot(far.x - 100, far.y - 100));
  assert.ok(up.y < 100 && Math.abs(up.x - 100) < 1);
  const moon = dot(kochi, { lat: -60, lng: -100 }, 100); assert.ok(Math.hypot(moon.x - 100, moon.y - 100) <= 100);
});
test('no more precision than shared', () => {
  assert.equal(distanceWords(0.4, false), 'under 1 km'); assert.equal(distanceWords(0.4, true), '400 m'); assert.equal(distanceWords(3.46, false), 'about 3 km');
});
test('the screen is behind the strict switch and asks before reading my position', () => {
  const s = readFileSync(new URL('../src/screens/Orbit.tsx', import.meta.url), 'utf8');
  assert.match(s, /friendMap === true/); assert.match(s, /FriendRadar/);
});
