import test from 'node:test';
import assert from 'node:assert/strict';
import { repliesFor, rupeesOf } from '../src/lib/bizShopRules';
test('a price without an amount is never shown as free', () => { assert.equal(rupeesOf(0), null); assert.equal(rupeesOf(25000), '₹250'); assert.equal(rupeesOf(25050), '₹250.50'); });
test('saved replies open only after a slash at the start', () => { const all = [{ short: 'thanks' }, { short: 'time' }, { short: 'hi' }];
  assert.deepEqual(repliesFor('/t', all).map(x => x.short), ['thanks', 'time']); assert.equal(repliesFor('/', all).length, 3); assert.equal(repliesFor('and/t', all).length, 0); assert.equal(repliesFor('/thanks a lot', all).length, 0); });
