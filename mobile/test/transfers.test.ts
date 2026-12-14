import { test } from 'node:test';
import assert from 'node:assert/strict';
import { sizeText, percent, stateOf, viewText, nameFor, problem } from '../src/lib/transfers';

const f = (name: string, size: number) => ({ uri: 'file:///' + name, name, size, mime: 'application/pdf' });
const MB = 1024 * 1024;

test('sizes, percent and link time read plainly', () => {
  assert.equal(sizeText(0), '0 KB'); assert.equal(sizeText(500), '1 KB'); assert.equal(sizeText(3.5 * MB), '3.5 MB'); assert.equal(sizeText(250 * MB), '250 MB'); assert.equal(sizeText(2.5 * 1024 * MB), '2.5 GB');
  assert.equal(percent(0, 0), 0); assert.equal(percent(50, 200), 25); assert.equal(percent(300, 200), 100);
  assert.equal(viewText(300), '5 minutes'); assert.equal(viewText(60), '1 minute'); assert.equal(viewText(45), '45 seconds');
});

test('a row is sending, done or stopped', () => {
  const row = { id: 't', name: 'n', cancelled: false, doneFiles: 0, totalFiles: 1, receivedBytes: 0, totalBytes: 9, complete: false };
  assert.equal(stateOf(row), 'sending'); assert.equal(stateOf({ ...row, complete: true }), 'done'); assert.equal(stateOf({ ...row, cancelled: true }), 'stopped');
  assert.equal(stateOf({ ...row, cancelled: true, complete: true }), 'done');      // stopping after everything arrived leaves the files there
});

test('the name and the reasons a choice is refused', () => {
  assert.equal(nameFor([f('a.pdf', 5)]), 'a.pdf'); assert.equal(nameFor([f('a.pdf', 5), f('b.pdf', 5)]), '2 files');
  assert.equal(problem([], 10 * MB, 100 * MB), 'Choose at least one file');
  assert.match(problem([f('a.pdf', 5), f('A.PDF', 5)], 10 * MB, 100 * MB)!, /Two files are named/);
  assert.match(problem([f('a.pdf', 0)], 10 * MB, 100 * MB)!, /is empty/);
  assert.match(problem([f('a.pdf', 11 * MB)], 10 * MB, 100 * MB)!, /larger than your 10 MB limit/);
  assert.match(problem([f('a.pdf', 9 * MB), f('b.pdf', 9 * MB)], 10 * MB, 12 * MB)!, /more than the 12 MB you have left/);
  assert.equal(problem([f('a.pdf', 9 * MB)], 10 * MB, 12 * MB), null);
});
