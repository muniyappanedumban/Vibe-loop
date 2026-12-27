import test from 'node:test'; import assert from 'node:assert/strict';
import { closesMine, inOneCall, mustHangUp, notHeard, onAnswer, onOffer, otherConnection, refused, takeCall } from '../src/lib/callRules';
import { textsWaiting, waitsForEarlier } from '../src/lib/outOrder';
test('an answer connects the caller, stops my other phone from ringing and leaves the phone that answered alone', () => {
  assert.equal(onAnswer(true, 'ringing', false), 'connect'); assert.equal(onAnswer(false, 'incoming', false), 'elsewhere');
  assert.equal(onAnswer(false, 'incoming', true), 'mine'); assert.equal(onAnswer(false, 'connected', true), 'mine');
});
test('a refused call ends here too; a lost detail does not end it', () => {
  assert.equal(refused('call.invite', 'calling_you'), 'theirs'); assert.equal(refused('call.invite', 'call_not_allowed'), 'over'); assert.equal(refused('call.answer', 'bad_state'), 'over');
  assert.equal(refused('call.ice', 'bad_state'), 'show'); assert.equal(refused('call.group.join', 'call_full'), 'show');
  assert.deepEqual(['idle', 'calling', 'ringing', 'incoming', 'connected', 'reconnecting', 'ended'].filter(mustHangUp), ['calling', 'ringing', 'connected', 'reconnecting']);
});
test('a second caller cannot take over the screen, and an older call that ends late does not free it', () => {
  assert.equal(inOneCall(), false); const a = takeCall('a'); const b = takeCall('b'); a(); assert.equal(inOneCall(), true); b(); assert.equal(inOneCall(), false);
});
test("a chat's words leave the outbox in order; files, failed ones and other chats hold nobody up", () => {
  const i = (id: string, more: any = {}): any => ({ id, account: 'A', kind: 'msg', path: '/conv/1/messages', status: 'queued', at: 1, body: { text: id }, ...more });
  const first = i('1', { nextAt: Date.now() + 5000 }), second = i('2');
  assert.equal(waitsForEarlier(second, [first, second]), true); assert.equal(waitsForEarlier(first, [first, second]), false);
  for (const more of [{ nextAt: Date.now() + 60_000 }, { status: 'failed' }, { status: 'paused' }, { file: {} }, { path: '/conv/2/messages' }, { account: 'B' }]) assert.equal(waitsForEarlier(second, [i('1', more), second]), false);
  assert.equal(waitsForEarlier(i('f', { file: {} }), [first]), false);
  assert.deepEqual(textsWaiting([first, second, i('f', { file: {} })], 'A', first.path).map(x => x.id), ['1', '2']);
});
test('two offers at once in a group call: one side keeps its own, the other starts afresh', () => {
  assert.equal(onOffer('stable', true), 'take'); assert.equal(onOffer('have-local-offer', true), 'mine'); assert.equal(onOffer('have-local-offer', false), 'fresh');
});
test('group call: a new connection on the other side is told apart, and nobody who is still heard is dropped', () => {
  const o = (n: string, v = 2) => `v=0\r\no=- ${n} ${v} IN IP4 127.0.0.1\r\ns=-\r\n`;
  assert.equal(otherConnection(o('11'), o('12')), true); assert.equal(otherConnection(o('11'), o('11', 3)), false); assert.equal(otherConnection(undefined, o('12')), false);
  assert.equal(notHeard(false, 'connected'), false); assert.equal(notHeard(false, 'failed'), true); assert.equal(notHeard(true, 'new'), false);
});
test('the end of an older call in the group does not end the one I am just starting', () => {
  assert.equal(closesMine(null, 'old'), false); assert.equal(closesMine('new', 'old'), false); assert.equal(closesMine('new', 'new'), true); assert.equal(closesMine(null, undefined), false);
});
