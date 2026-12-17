import { test } from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import { find, newPlace, ready, whole } from '../src/lib/businessLists';

test('a count is a whole number, never below 0', () => { assert.equal(whole('12 kg'), 12); assert.equal(whole('-5'), 5); assert.equal(whole('abc'), 0); assert.equal(whole('99999999999'), 10_000_000); });
test('find looks at name, person and what they bring', () => { const r = [{ name: 'Bean House', person: 'Anu', brings: 'Coffee' }, { name: 'Milk', person: 'Raj', brings: '' }]; assert.equal(find(r, 'coffee').length, 1); assert.equal(find(r, 'raj')[0].name, 'Milk'); assert.equal(find(r, ' ').length, 2); });
test('lines without a name are not sent', () => { const p = { ...newPlace(), stock: [{ name: ' Beans ', qty: 2, unit: 'kg', low: 1 }, { name: ' ', qty: 1, unit: '', low: 0 }] }; assert.deepEqual(ready(p).stock.map(l => l.name), ['Beans']); });
test('both screens ask the master and their own switch, and say who sees the list', () => { const s = fs.readFileSync(new URL('../src/screens/BusinessLists.tsx', import.meta.url), 'utf8');
  for (const w of ["useSwitch('loopvibBusiness')", "useSwitch('bizSuppliers')", "useSwitch('bizPlaces')", 'Only the owner and admins', 'does not change the stock in your shop']) assert.ok(s.includes(w), w); });
test('an event shows how many come and tells that the business does not see who', () => { const s = fs.readFileSync(new URL('../src/screens/BusinessBuzz.tsx', import.meta.url), 'utf8'); assert.match(s, /The business sees how many come, not who/); assert.match(s, /useSwitch\('bizEvents'\)/); });
