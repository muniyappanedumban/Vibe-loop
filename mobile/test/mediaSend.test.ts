import { test } from 'node:test';
import assert from 'node:assert/strict';
import { audioSession } from '../src/lib/audioSession.ts';
import { sendHelp } from '../src/lib/sendError.ts';

test('playback mode is restored after a recording, and never set during one', async () => {
  const calls: boolean[] = []; const a = audioSession(async m => { calls.push(m.allowsRecording); });
  await a.playback(); await a.beginRecording();
  assert.equal(await a.playback(), false);               // a feed clip starting mid-recording must not cut the mic
  await a.endRecording();
  assert.deepEqual(calls, [false, true, false]);
  assert.equal(await a.playback(), true);                // and every later play sets it again
});
test('a failed start or a call does not leave the mic held', async () => {
  let fail = true; const a = audioSession(async () => { if (fail) throw new Error('x'); });
  await assert.rejects(a.beginRecording()); fail = false;
  assert.equal(await a.playback(), true);
  const off = a.holdMic(); assert.equal(await a.playback(), false); off(); off(); assert.equal(await a.playback(), true);
});
test('outbox errors say what to do', () => {
  assert.match(sendHelp(400, 'Empty chunk'), /Tap Retry/);
  assert.match(sendHelp(415, "File contents don't match an allowed type"), /pick it again/);
  assert.match(sendHelp(0, undefined), /by itself/);
  assert.match(sendHelp(503, 'x'), /Tap Retry in a minute/);
  assert.match(sendHelp(429, 'Too many unfinished uploads — finish or wait'), /Discard/);
  assert.equal(sendHelp(403, 'Only admins can post in this group'), 'Only admins can post in this group.');
  assert.match(sendHelp(409, 'Wait until they accept your message request'), /Waiting for them to accept\. Up to 1 message go/);
  assert.match(sendHelp(409, 'Wait until they accept your message request: up to 3 messages go before that'), /Up to 3 messages go before that; this one sends after/);
  assert.match(sendHelp(429, 'They haven’t replied yet: up to 20 messages an hour until they do'), /up to 20 messages an hour until they do\. Tap Retry later\./);
  assert.match(sendHelp(429, 'Slow mode: wait 20 s'), /20 s\. Wait, then tap Retry/);
  assert.match(sendHelp(undefined, undefined), /Tap Retry/);
});
