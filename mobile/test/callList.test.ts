import { test } from 'node:test';
import assert from 'node:assert/strict';
import { callsPath } from '../src/chat/callList';
test('the call list asks for its kind and for calls older than the last one shown', () => {
  assert.equal(callsPath('all'), '/calls?limit=50'); assert.equal(callsPath('missed'), '/calls?limit=50&kind=missed'); assert.equal(callsPath('out', 'call_1'), '/calls?limit=50&kind=out&before=call_1');
});
