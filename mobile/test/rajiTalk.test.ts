import { test } from 'node:test';
import assert from 'node:assert/strict';
import { clock, micOpen, saysBye, talkState } from '../src/lib/rajiTalk.ts';
const base = { live: true, muted: false, busy: false, speaking: false, offline: false };
test('the microphone is open only while RAJI is waiting for the person', () => {
  assert.equal(talkState(base), 'listening'); assert.ok(micOpen(talkState(base)));
  for (const x of [{ live: false }, { muted: true }, { busy: true }, { speaking: true }, { offline: true }]) assert.equal(micOpen(talkState({ ...base, ...x })), false, JSON.stringify(x));
  assert.equal(talkState({ ...base, live: false, speaking: true }), 'ended');
});
test('the time and the words that end the talk', () => {
  assert.equal(clock(0), '0:00'); assert.equal(clock(65), '1:05'); assert.equal(clock(3725), '1:02:05');
  assert.ok(saysBye('Bye RAJI')); assert.ok(saysBye('end the call')); assert.ok(!saysBye('stop at the shop tomorrow'));
});
