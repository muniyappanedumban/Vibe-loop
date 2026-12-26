import { test } from 'node:test';
import assert from 'node:assert/strict';
import { found, inWords, toFind } from '../src/personBox.ts';

test('a name is searched; an ID, one sign and the person just chosen are not', () => {
  const riya = { id: 'u1', handle: '@riya', name: 'Riya' };
  assert.deepEqual([toFind(' riya ', null), toFind('@@riya', null), toFind('r', null), toFind('usr_riya', null), toFind('u1', riya), toFind('u12', riya)], ['riya', '@riya', '', '', '', 'u12']);
  assert.deepEqual([found([riya]), found({ items: [riya] }), found({}), found(Array(20).fill(riya)).length], [[riya], [riya], [], 8]);
  assert.deepEqual([inWords(riya), inWords({ id: 'u2', handle: '', name: '' })], ['Riya · @riya', 'u2']);
});
