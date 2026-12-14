import { test } from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import { dayOf, daysUpTo, isDay, leavers, parseDay, putEntry, rootOf } from '../src/lib/myDayStoreCore.ts';

test('a day is the phone\'s own date', () => {
  assert.equal(dayOf(new Date(2026, 11, 14, 0, 30)), '2026-12-14');
  assert.ok(isDay('2028-02-29')); assert.ok(!isDay('2026-02-30')); assert.ok(!isDay('today'));
  assert.deepEqual(daysUpTo('2027-01-01', 3), ['2026-12-30', '2026-12-31', '2027-01-01']);
});
test('the same id changes an entry, a new one is added in time order', () => {
  const a = { id: 'water', kind: 'water' as const, at: 5, value: 1 }, b = { id: 'm', kind: 'meal' as const, at: 2, value: 'dosa' };
  assert.deepEqual(putEntry(putEntry([a], b), { ...a, value: 2 }).map(e => [e.id, e.value]), [['m', 'dosa'], ['water', 2]]);
});
test('damaged text is an empty day', () => { for (const t of [null, '{', '{}', '[null,3]']) assert.deepEqual(parseDay(t), []); });
test('one account never matches another account\'s keys', () => { assert.ok(!(rootOf('12') + 'd:x').startsWith(rootOf('1'))); });
test('health data has no way out: the store calls no server and writes no log', () => {
  const s = fs.readFileSync(new URL('../src/lib/myDayStore.ts', import.meta.url), 'utf8').replace(/\/\/.*$/gm, '');
  assert.match(s, /import \{ useSession \} from '\.\/api'/); assert.doesNotMatch(s, /\bcall\(|fetch\(|console\.|crash|XMLHttp/);
});
test('an erased account loses its notes after the date; one that came back keeps them', () => {
  assert.deepEqual(leavers({ a: 5, b: 5, c: 50 }, ['a'], 10), { back: ['a'], gone: ['b'] });
});
