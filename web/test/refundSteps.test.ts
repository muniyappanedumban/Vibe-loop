// R113: refund request step list (only the server's own statuses).
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { refundSteps } from '../src/refundSteps.ts';

const st = (s: string) => refundSteps(s).map(x => `${x.key}:${x.state}`).join(' ');
test('requested is the current step; decision and refund still to come', () => assert.equal(st('requested'), 'requested:current decision:todo refunded:todo'));
test('approved waits on the refund; refunded completes every step', () => {
  assert.equal(st('approved'), 'requested:done approved:done refunded:current');
  assert.equal(st('refunded'), 'requested:done approved:done refunded:done');
});
test('rejected and failed stop the line', () => {
  assert.equal(st('rejected'), 'requested:done rejected:stopped');
  assert.equal(st('failed'), 'requested:done approved:done failed:stopped');
});
test('an unknown server status is shown as it is, never mapped to a made-up step', () => assert.equal(st('on_hold'), 'requested:done on_hold:current'));
