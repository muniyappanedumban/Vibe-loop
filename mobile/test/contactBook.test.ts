import { test } from 'node:test'; import assert from 'node:assert/strict';
import { allTicked, book, chosen, look, plainNumber, tick, tickAll, tickNumber } from '../src/lib/contactBook';
const raw = [
  { id: '3', name: 'Ravi Kumar', phoneNumbers: [{ number: '+91 98400 12345' }, { number: '098400 12345' }, { number: '044-2345 6789' }] },
  { id: '1', name: 'asha', phoneNumbers: [{ number: '98400 55555' }] }, { id: '9', name: 'Asha', phoneNumbers: [{ number: '+919840055555' }] },
  { id: '2', name: 'Bank', phoneNumbers: [{ number: '1800' }] }, { id: '4', name: '', phoneNumbers: [{ number: '9000000001' }] }, { id: '5', name: 'No number' }];
const list = book(raw);
test('one number written three ways is one, short codes are left out, A to Z', () => {
  assert.equal(plainNumber('+91 98400-12345'), '9840012345'); assert.equal(plainNumber('09840012345'), '9840012345'); assert.equal(plainNumber('1800'), null); assert.equal(plainNumber('+44 7700 900123'), '+447700900123');
  assert.deepEqual(list.map(c => c.name), ['90000 00001', 'asha', 'Ravi Kumar']); assert.deepEqual(list[2].numbers, ['9840012345', '4423456789']);
});
test('search by name, by part of a number, and with +91 or 0 in front', () => {
  const f = (q: string) => look(list, q).map(c => c.id);
  assert.deepEqual(f('kum'), ['3']); assert.deepEqual(f('12345'), ['3']); assert.deepEqual(f('+91 98400 12345'), ['3']); assert.deepEqual(f('098400'), ['1', '3']); assert.deepEqual(f('zzz'), []); assert.equal(f(' ').length, 3);
});
test('tick one, one number of several, or all that are shown', () => {
  let t = tick({}, list[2]); assert.equal(chosen(t).length, 2); t = tickNumber(t, list[2], '4423456789'); assert.deepEqual(chosen(t), ['9840012345']); assert.equal(allTicked(t, [list[2]]), false);
  assert.deepEqual(tickNumber(t, list[2], '9840012345'), {}); assert.deepEqual(tick(tick({}, list[1]), list[1]), {});
  const all = tickAll({}, list, true); assert.equal(allTicked(all, list), true); assert.equal(chosen(all).length, 4); assert.deepEqual(Object.keys(tickAll(all, [list[0]], false)).sort(), ['1', '3']);
});
