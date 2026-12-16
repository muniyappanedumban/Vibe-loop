import test from 'node:test';
import assert from 'node:assert/strict';
import { hoursWord, lengths, onDays, planDays, priceWord, stateWord } from '../src/lib/homeRules';
const t = (_: string, en: string) => en; const at = Date.parse('2026-12-20T18:45:00Z');      // 21 December, 00:15 in India
test('more days keep India’s clock', () => { assert.deepEqual(onDays(at, ['2026-12-21', '2026-12-23']).map(x => new Date(x).toISOString()), ['2026-12-20T18:45:00.000Z', '2026-12-22T18:45:00.000Z']); });
test('a week is seven days from the first, without closed ones', () => { const d = planDays(at, 'week', ['2026-12-25']); assert.equal(d[0], '2026-12-21'); assert.equal(d.length, 6); assert.equal(planDays(at, 'month', []).length, 30); assert.deepEqual(planDays(at, 'hour', []), ['2026-12-21']); });
test('lengths and words', () => { assert.deepEqual(lengths(60, 360), [60, 90, 120, 150, 180, 210, 240, 300, 360]); assert.equal(hoursWord(90, t), '1 h 30 min'); assert.equal(hoursWord(120, t), '2 hours'); assert.equal(hoursWord(45, t), '45 minutes'); assert.equal(priceWord('hour', '₹200', t), '₹200 an hour'); });
test('a state in plain words', () => { assert.equal(stateWord('yes', 'way', t), 'On the way'); assert.equal(stateWord('yes', null, t), 'Booked'); assert.equal(stateWord('came', 'ended', t), 'Finished'); });
