import test from 'node:test'; import assert from 'node:assert/strict';
import { readDay, showDay } from '../src/lib/openingHours';
test('opening hours: typed, closed and wrong', () => {
  assert.deepEqual(readDay('9-18'), { open: '09:00', close: '18:00' }); assert.deepEqual(readDay(' 20:30 – 2 '), { open: '20:30', close: '02:00' });
  assert.equal(readDay(' '), null);
  for (const x of ['9', '25-3', '9-9', '9:70-10', 'open']) assert.equal(readDay(x), undefined);
  assert.equal(showDay(readDay('9-18')), '09:00-18:00'); assert.equal(showDay(null), '');
});
