import test from 'node:test';
import assert from 'node:assert/strict';
import { roleWord, staffFirst, type StaffRow } from '../src/staffSignIns';

const p = (name: string, twoFactor: boolean, failed30: number): StaffRow => ({ id: name, name, handle: `@${name}`, role: 'support', suspended: false, twoFactor, last: null, failed30, hidden: false, canEnd: true, devices: [] });
test('who needs a look comes first, and alone when asked', () => {
  const all = [p('Asha', true, 0), p('Bala', true, 4), p('Chitra', false, 0)];
  assert.deepEqual(staffFirst(all, false).map(x => x.name), ['Chitra', 'Bala', 'Asha']);
  assert.deepEqual(staffFirst(all, true).map(x => x.name), ['Chitra', 'Bala']);
  assert.equal(roleWord('support_manager'), 'Support manager');
});
