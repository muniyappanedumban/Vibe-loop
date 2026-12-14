import { test } from 'node:test'; import assert from 'node:assert/strict';
import { loudest } from '../src/chat/speakerRule';
test('the loudest speaker, or nobody under the noise floor', () => {
  assert.equal(loudest([]), null); assert.equal(loudest([['a', 0.01], ['b', 0.04]]), null); assert.equal(loudest([['a', 0.2], ['b', 0.5]]), 'b');
});
