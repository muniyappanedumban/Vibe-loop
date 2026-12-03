import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { BROKEN, changed, lockedIn, pinProblem, readPins, waitsFor, which } from '../src/lib/appPinRules.ts';
const src = (p: string) => readFileSync(new URL('../' + p, import.meta.url), 'utf8'); const P = { salt: 's', rounds: 5, pin: 'A', second: 'B' };
test('which PIN it is', () => { assert.equal(which(P, 'A'), 'own'); assert.equal(which(P, 'B'), 'second'); assert.equal(which(P, 'C'), null); assert.equal(which({ ...P, second: undefined }, ''), null); assert.equal(which({ ...P, second: 'A' }, 'A'), 'second'); });
test('with the second PIN only the second one changes', () => {
  assert.deepEqual(changed(P, 'second', { salt: 's', rounds: 5, pin: 'N', second: 'X' }), { ...P, second: 'N' }); assert.deepEqual(changed(P, 'own', { salt: 't', rounds: 5, pin: 'N' }), { salt: 't', rounds: 5, pin: 'N' });
});
test('what can be chosen', () => { assert.equal(pinProblem('123456', '123456', ''), null); assert.equal(pinProblem('123456', '123456', '654321'), null); for (const a of [['12345', '12345', ''], ['123456', '123457', ''], ['123456', '123456', '123456'], ['123456', '123456', '12']]) assert.ok(pinProblem(a[0], a[1], a[2])); });
test('damaged storage is never "no PIN"', () => { assert.equal(readPins(null), null); assert.equal(readPins('{'), BROKEN); assert.equal(readPins('{}'), BROKEN); assert.equal(which(BROKEN, 'x'), null); assert.deepEqual(readPins(JSON.stringify(P)), P); });
test('locked chats in the saved list, and what waits to be sent in them', () => { const l = lockedIn(JSON.stringify({ convs: [{ id: 'a', locked: true }, { id: 'b' }] })); assert.deepEqual(l, ['a']); assert.deepEqual(lockedIn('x'), []); assert.ok(waitsFor('/conv/a/messages', l)); assert.ok(!waitsFor('/conv/ab/messages', l)); });
test('nothing is loaded before the server hides them', () => {
  const api = src('src/lib/api.ts'), pin = src('src/lib/appPin.ts'), o = pin.slice(pin.indexOf('export async function opened'));
  assert.match(api, /cover\.holds\(st\.activeId\)\) await cover\.clear/); assert.match(api, /part !== cover\.no/); assert.match(src('src/lib/realtime.ts'), /cover\.holds\(id\)/);
  assert.ok(o.indexOf('saveHold()') > 0 && o.indexOf('saveHold()') < o.indexOf('chat.reset()') && o.indexOf('multiRemove') < o.indexOf('loadAll'));
});
