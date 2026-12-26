import { test } from 'node:test'; import assert from 'node:assert/strict';
import { allSoon, nextPlanned, pausedNow, soonKey } from '../src/lib/plannedWork';
const w = { key: 'a', app: false, title: 'Shop rests', startsAt: 1000, until: 2000 };
test('before: my own rows, and never the public row of another zone', () => {
  assert.equal(nextPlanned(allSoon([w], []), 500, null)?.title, 'Shop rests');
  assert.equal(nextPlanned(allSoon(undefined, [{ title: 'Other zone', startsAt: 900, planned: true }]), 500, null), null);
  assert.equal(nextPlanned(allSoon([], [{ title: 'Notice', startsAt: 900 }]), 500, null)?.title, 'Notice');
});
test('while it runs: a part is named, the whole app has its own page, closed stays closed', () => {
  assert.equal(pausedNow([w], 1500, null)?.title, 'Shop rests'); assert.equal(pausedNow([{ ...w, app: true }], 1500, null), null);
  assert.equal(pausedNow([w], 2000, null), null); assert.equal(pausedNow([w], 1500, soonKey(w)), null);
});
