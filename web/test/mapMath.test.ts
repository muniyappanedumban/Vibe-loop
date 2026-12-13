import { test } from 'node:test';
import assert from 'node:assert/strict';
import { INDIA, ring, toLatLng, toXY, viewFor } from '../src/mapMath.ts';

test('a click on the map turns back into the same place', () => {
  const [x, y] = toXY(INDIA, 13.0827, 80.2707); const [la, ln] = toLatLng(INDIA, x, y);
  assert.ok(Math.abs(la - 13.0827) < 1e-3 && Math.abs(ln - 80.2707) < 1e-3);
});
test('a circle outline stays the chosen km from its centre', () => {
  for (const [la, ln] of ring(12.12, 78.16, 10, 12)) {
    const km = Math.hypot((la - 12.12) * 111.32, (ln - 78.16) * 111.32 * Math.cos(12.12 * Math.PI / 180));
    assert.ok(Math.abs(km - 10) < 0.2, String(km));
  }
});
test('the view for an area shows all of it and never more than India', () => {
  assert.ok(viewFor(12, 78, 10).span * 111.32 >= 20); assert.equal(viewFor(12, 78, 5000).span, 33);
});
