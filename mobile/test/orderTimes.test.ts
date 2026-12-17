import test from 'node:test';
import assert from 'node:assert/strict';
import { timeRows } from '../src/lib/orderTimes';
const t = (_: string, en: string) => en, when = (n: number) => `T${n}`, names = { here: 'Here', start: 'Start', arrive: 'Arrival' };
test('off draws nothing; an estimate is said as about; what is not known is said so', () => {
  assert.deepEqual(timeRows(null, names, when, t), []);
  const r = timeRows({ here: { about: null, at: 5, late: 7 }, start: { about: 9, at: null, late: 0 }, arrive: { about: null, at: null, late: 0 } }, names, when, t);
  assert.deepEqual(r.map(x => [x.text, x.late, x.done]), [['T5', '7 min late', true], ['About T9', '', false], ['Not known yet', '', false]]);
});
