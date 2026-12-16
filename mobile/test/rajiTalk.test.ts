import { test } from 'node:test';
import assert from 'node:assert/strict';
import { afterHalt, clock, heardOver, micOpen, paperAt, paperDay, saysBye, talkState } from '../src/lib/rajiTalk.ts';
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
test('speaking over RAJI: its own voice never stops it, the person\'s words do', () => {
  const r = 'You have two things today. First, call the dentist at four.';
  for (const x of ['you have two things', 'First call the dentist', 'things to day', '']) assert.equal(heardOver(x, r), null, x);
  assert.equal(heardOver('call the dentist wait move it to 6 pm', r), 'wait move it to 6 pm'); assert.equal(heardOver('Stop', r), 'Stop'); assert.equal(heardOver('நில்லு', r), 'நில்லு'); assert.equal(heardOver('stop', 'I can stop the alarm'), null);
  assert.equal(heardOver('please move that one', r), 'please move that one'); assert.equal(afterHalt('Wait, RAJI, move it to 6'), 'move it to 6'); assert.equal(afterHalt('Stop.'), '');
});
test('a day as people type it', () => {
  const t = paperAt('21/12/2026', '9:30')!; assert.deepEqual(paperDay(t), { day: '21/12/2026', hour: '9:30' }); for (const [d, h] of [['31/02/2027', '9:00'], ['21/12/26', '9:00'], ['21/12/2026', '25:00'], ['', '']]) assert.equal(paperAt(d, h), null);
});
