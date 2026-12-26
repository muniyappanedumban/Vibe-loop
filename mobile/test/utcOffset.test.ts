import test from 'node:test'; import assert from 'node:assert/strict';
import { offsetMinutes, offsetText, isAwake } from '../src/lib/utcOffset';
test('a time difference is typed like a clock and kept in minutes', () => {
  for (const [s, v] of [['+5:30', 330], ['5:30', 330], ['UTC+05:30', 330], ['-4', -240], ['−3:30', -210], ['0', 0], ['-0', 0], ['14', 840]] as const) assert.equal(offsetMinutes(s), v, s);
  for (const s of ['', '330', '5:75', '15', '-13', 'India']) assert.equal(offsetMinutes(s), null, s);
  for (const m of [330, -210, 0, 345, -720, 840]) assert.equal(offsetMinutes(offsetText(m)), m);
});

test('awake: ordinary hours, hours over midnight, the edges, the same hour twice', () => {
  assert.equal(isAwake(9 * 60, 9, 22), true); assert.equal(isAwake(22 * 60, 9, 22), false); assert.equal(isAwake(3 * 60, 9, 22), false);
  assert.equal(isAwake(60, 18, 4), true); assert.equal(isAwake(12 * 60, 18, 4), false); assert.equal(isAwake(5, 7, 7), true); assert.equal(isAwake(-60, 9, 22), false);
});
