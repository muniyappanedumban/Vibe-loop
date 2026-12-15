import { test } from 'node:test';
import assert from 'node:assert/strict';
import { whyNot } from '../src/lib/rjiRoom';
const GB = 1024 ** 3;
test('no room or no charge: it says so before anything is downloaded', () => {
  assert.equal(whyNot(1000, 5 * GB, 0.8, false), null); assert.match(whyNot(1000, 1 * GB, 0.8, false)!, /free about 600 MB/);
  assert.match(whyNot(1000, 5 * GB, 0.1, false)!, /battery is low/); assert.equal(whyNot(1000, 5 * GB, 0.1, true), null);
});
test('what the phone does not tell never blocks', () => { assert.equal(whyNot(1000, null, null, false), null); assert.equal(whyNot(1000, 0, -1, false), null); });
