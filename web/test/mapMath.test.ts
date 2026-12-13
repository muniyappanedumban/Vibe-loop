import { test } from 'node:test';
import assert from 'node:assert/strict';
import { INDIA, ring, toLatLng, toXY, viewFor } from '../src/mapMath.ts';

test('a click on the map turns back into the same place', () => {
  const [x, y] = toXY(INDIA, 13.0827, 80.2707); const [la, ln] = toLatLng(INDIA, x, y);
  assert.ok(Math.abs(la - 13.0827) < 1e-3 && Math.abs(ln - 80.2707) < 1e-3);
});
test('a circle outline stays the chosen km from its centre', () => {
  for (const [la, ln] of ring(12.12, 78.16, 10, 12)) {
    const km = Math.hypot((la - 12.12) * 111.32, (ln - 78.16) * 111.32 * Math.cos(12.12 * Math.PI / 180));      // flat-earth check, fine at 10 km
    assert.ok(Math.abs(km - 10) < 0.2, String(km));
  }
});
test('the view for an area shows all of it and never more than India', () => {
  assert.ok(viewFor(12, 78, 10).span * 111.32 >= 20); assert.equal(viewFor(12, 78, 5000).span, 33);
});

import { bgOk, tilesFor, tileUrl, W, H } from '../src/mapMath.ts';
test('map tiles cover the view; the background shows only for a safe address', () => {
  const t = tilesFor(INDIA); assert.ok(t.length > 0 && t.length <= 60);
  assert.ok(Math.min(...t.map(x => x.left)) <= 0 && Math.max(...t.map(x => x.left + x.size)) >= W && Math.min(...t.map(x => x.top)) <= 0 && Math.max(...t.map(x => x.top + x.size)) >= H);
  assert.ok(bgOk({ url: 'https://maps.example/{z}/{x}/{y}.png' })); assert.ok(!bgOk(null) && !bgOk({ url: 'http://maps.example/{z}/{x}/{y}.png' }) && !bgOk({ url: 'https://maps.example/a.png' }));
  assert.equal(tileUrl('https://maps.example/{z}/{x}/{y}.png', { z: 5, x: 22, y: 14, left: 0, top: 0, size: 1 }), 'https://maps.example/5/22/14.png');
});
