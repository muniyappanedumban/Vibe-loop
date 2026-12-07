import test from 'node:test';
import assert from 'node:assert/strict';
import { composeChips } from '../src/chat/composeChips';
const keys = (o: Parameters<typeof composeChips>[0]) => composeChips(o).map(([k]) => k);

test('Send later is offered only while features.sendLater is on (the server refuses it otherwise)', () => {
  assert.deepEqual(keys({ sealedOn: false, once: 'plain', laterOn: true }), ['poll', 'viewonce', 'later']);
  assert.deepEqual(keys({ sealedOn: false, once: 'plain', laterOn: false }), ['poll', 'viewonce']);
});
test('never in a sealed chat, and View once follows its own choice', () => {
  assert.deepEqual(keys({ sealedOn: true, once: 'plain', laterOn: true }), ['poll', 'viewonce']);
  assert.deepEqual(keys({ sealedOn: false, once: 'hidden', laterOn: true }), ['poll', 'later']);
});
