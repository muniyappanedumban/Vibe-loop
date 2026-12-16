// A parcel with somebody on the way: what must be there before anybody is asked.
import test from 'node:test';
import assert from 'node:assert/strict';
import { EMPTY, kgOf, missing, parcelOf } from '../src/lift/parcelRules.ts';
const r = { sizes: [{ key: 'small', name: 'Small', note: '', kg: 3 }], never: 'x', ready: true }, full = { size: 'small', kg: '2.5', what: 'Books', to: 'Meena', photo: '/media/a.jpg', allowed: true };
test('the first missing thing is named, in the order of the page', () => {
  assert.equal(missing(EMPTY, r), 'size'); assert.equal(missing({ ...full, kg: '' }, r), 'kg'); assert.equal(missing({ ...full, kg: '3.2' }, r), 'heavy'); assert.equal(missing({ ...full, what: ' ' }, r), 'what');
  assert.equal(missing({ ...full, to: '' }, r), 'to'); assert.equal(missing({ ...full, photo: null }, r), 'photo'); assert.equal(missing({ ...full, allowed: false }, r), 'allowed'); assert.equal(missing(full, r), null);
});
test('the weight goes up to the next whole kg, never down', () => { assert.equal(kgOf('2,1'), 3); assert.equal(kgOf('0'), null); assert.equal(kgOf('abc'), null); assert.equal(parcelOf(full).kg, 3); });
