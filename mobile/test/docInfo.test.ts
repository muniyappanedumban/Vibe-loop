import { test } from 'node:test';
import assert from 'node:assert/strict';
import { canRead, docKind, firstPart } from '../src/lib/docInfo.ts';
test('file kinds, what can be read in the chat, and how much of it', () => {
  assert.deepEqual(['a.PDF', 'a.docx', 'a.xlsx', 'a.pptx', 'a.txt', 'a.zip', 'a', undefined].map(docKind), ['pdf', 'word', 'sheet', 'slides', 'text', 'zip', 'other', 'other']);
  assert.equal(canRead('a.txt', 10), true); assert.equal(canRead('a.txt', 2e6), false); assert.equal(canRead('a.pdf', 10), false); assert.equal(canRead('a.txt', undefined), false);
  assert.equal(firstPart('abc', 3), 'abc'); assert.equal(firstPart('abcd', 3), 'abc…');
});
