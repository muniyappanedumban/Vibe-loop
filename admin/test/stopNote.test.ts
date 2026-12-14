import { test } from 'node:test'; import assert from 'node:assert/strict';
import { stopNote, feeWaits, waitingStops } from '../src/stopNote.ts';
test('the note says a second person also for the owner only while money-switch approvals are on', () => {
  assert.equal(feeWaits({ enabled: true, feeSwitches: true }), true);
  assert.equal(feeWaits({ enabled: false, feeSwitches: true }), false);
  assert.match(stopNote({ enabled: true, feeSwitches: true }), /also for the owner/);
  assert.doesNotMatch(stopNote({ enabled: true, feeSwitches: false }), /also for the owner/);
  assert.match(stopNote(null), /the server decides/);
});
test('waiting stops come from requests to take a stop off only', () => {
  assert.deepEqual(waitingStops([{ target: 'kill.off', payload: { key: 'publishing' } }, { target: 'kill.switch', payload: { key: 'payouts', value: { on: false } } },
    { target: 'tax.rules', payload: { key: 'x' } }, { target: 'kill.off', payload: { key: 'publishing' } }, { target: 'kill.off', payload: null }]), ['publishing', 'payouts']);
  assert.deepEqual(waitingStops(null), []);
});
