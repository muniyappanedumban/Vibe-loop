import { test } from 'node:test';
import assert from 'node:assert/strict';
import { actionCall, READ, REPLY } from '../src/lib/pushActions';
const d = { params: { id: 'c_abc123' } };
test('mark read and reply call the chat routes', () => {
  assert.deepEqual(actionCall(READ, d), { path: '/conv/c_abc123/read', body: {} });
  assert.deepEqual(actionCall(REPLY, d, ' hi '), { path: '/conv/c_abc123/messages', body: { text: 'hi', kind: 'text' } });
});
test('nothing for a plain tap, an empty reply or a bad id', () => {
  assert.equal(actionCall(undefined, d), null);
  assert.equal(actionCall(REPLY, d, '  '), null);
  assert.equal(actionCall(READ, { params: { id: '../x' } }), null);
});
