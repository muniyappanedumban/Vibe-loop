import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { holdUntilAnswered, rtcConfig } from '../src/lib/callIce';

test('the caller\'s addresses go out when the call is answered, in order, and at once after that', () => {
  const sent: number[] = []; const h = holdUntilAnswered<number>(c => sent.push(c)); h.add(1); h.add(2); assert.deepEqual(sent, []);
  h.answered(); assert.deepEqual(sent, [1, 2]); h.add(3); h.answered(); assert.deepEqual(sent, [1, 2, 3]);
  const now: number[] = []; holdUntilAnswered<number>(c => now.push(c), true).add(1); assert.deepEqual(now, [1]);   // who answers sends at once
});
test('relay only when the server says so', () => { assert.deepEqual(rtcConfig({ iceServers: [1], policy: 'relay' }), { iceServers: [1], iceTransportPolicy: 'relay' }); assert.deepEqual(rtcConfig({ iceServers: [1] }), { iceServers: [1] }); });
test('both kinds of call use them', () => {
  const p = readFileSync('src/chat/screens/Parity.tsx', 'utf8'), g = readFileSync('src/chat/screens/GroupCall.tsx', 'utf8');
  assert.match(p, /RTCPeerConnection\(rtcConfig\(ice\)\)/); assert.match(p, /flushIce\(\); myIce\.current\.answered\(\)/); assert.match(g, /RTCPeerConnection\(rtcConfig\(ice\.current\)\)/);
  for (const s of [p, g]) assert.doesNotMatch(s, /RTCPeerConnection\(\{/);
});
