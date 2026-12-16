import assert from 'node:assert/strict'; import { test } from 'node:test';
import { aboutDays, choices, fits, proofs, stops, type Company, type Found } from '../src/shop/send';
const post: Company = { id: 'post', name: 'India Post', form: 'AA999999999AA', days: [3, 4] };
test('a number has the form of its company', () => { assert.ok(fits(post.form, 'ea 123456785 in')); assert.ok(!fits(post.form, '12345')); assert.ok(fits(null, 'AB-1234')); assert.ok(!fits(null, 'AB#1234')); assert.ok(fits('*9-A', 'B1-C')); });
test('sent needs a company and a photo or the number', () => { assert.equal(stops(undefined, 'x', true), 'company'); assert.equal(stops(post, '', false), 'slip'); assert.equal(stops(post, '', true), null); assert.equal(stops(post, '123456', true), 'form'); assert.equal(stops(post, 'EA123456785IN', false), null); });
test('a receipt is never offered as the parcel number', () => { const l: Found[] = [{ number: 'A', kind: 'article', follows: true }, { number: 'B', kind: 'receipt', follows: false }, { number: 'C', kind: '', follows: null }]; assert.deepEqual(choices(l).map(x => x.number), ['A', 'C']); assert.deepEqual(proofs(l), ['B']); });
test('days in words', () => { assert.equal(aboutDays([3, 4]), '3 to 4 days'); assert.equal(aboutDays([1, 1]), '1 day'); });
