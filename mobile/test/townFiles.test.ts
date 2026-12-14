import { test } from 'node:test';
import assert from 'node:assert/strict';
import { fileProblem, fileSizeLabel, canRemoveFile } from '../src/lib/townFiles.ts';
test('type and size before uploading', () => {
  assert.equal(fileProblem({ name: 'notes.pdf', size: 1000 }, 25), null);
  assert.equal(fileProblem({ name: 'setup.EXE', size: 10 }, 25), 'type');
  assert.equal(fileProblem({ name: 'big.zip', size: 26 * 1024 * 1024 }, 25), 'size');
});
test('labels and who may remove', () => {
  assert.equal(fileSizeLabel(2 * 1024 * 1024), '2.0 MB'); assert.equal(fileSizeLabel(10), '1 KB');
  assert.equal(canRemoveFile({ mine: false }, true), true); assert.equal(canRemoveFile({ mine: false }, false), false);
});
