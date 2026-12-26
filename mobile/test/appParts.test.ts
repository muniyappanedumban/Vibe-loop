import test from 'node:test'; import assert from 'node:assert/strict';
import { findParts } from '../src/lib/appParts';
const R = [{ route: 'ShopHome', label: 'Shopping', sub: 'Products, food and shops near you' }, { route: 'LiftGo', label: 'Lift', sub: 'Rides you share' }, { route: 'MyDay', label: 'My Day', sub: 'Your health notes' }, { route: 'LiftGo', label: 'Go', sub: 'Lifts' }];
const at = (q: string, f?: (x: string) => string) => findParts(R, q, f).map(r => r.route);
test('a part is found by its name, by a word of it, by what people call it and by what it does; each once', () => {
  assert.deepEqual(at('lift'), ['LiftGo']); assert.deepEqual(at('MY day'), ['MyDay']); assert.deepEqual(at('day'), ['MyDay']); assert.deepEqual(at('taxi'), ['LiftGo']); assert.deepEqual(at('notes'), ['MyDay']); assert.deepEqual(at('shop'), ['ShopHome']);
});
test('the name shown in this language counts; one letter or nothing near finds nothing', () => { assert.deepEqual(at('लिफ्ट', x => (x === 'Lift' ? 'लिफ्ट' : x)), ['LiftGo']); assert.deepEqual(at('l'), []); assert.deepEqual(at('zebra'), []); });
