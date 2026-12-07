// R95: collapsible comment threads, OFF unless features.commentThreads is on.
import { test } from 'node:test'; import assert from 'node:assert/strict'; import { readFileSync } from 'node:fs';
import { threadFolded, countReplies } from '../src/lib/commentThreads';
test('folded only with replies and not opened', () => {
  assert.equal(threadFolded(0, false), false); assert.equal(threadFolded(2, false), true); assert.equal(threadFolded(2, true), false);
});
test('counts replies at every depth and survives a loop', () => {
  const items = [{ id: 'a' }, { id: 'b', replyTo: 'a' }, { id: 'c', replyTo: 'b' }, { id: 'd', replyTo: 'a' }, { id: 'x', replyTo: 'y' }, { id: 'y', replyTo: 'x' }];
  assert.equal(countReplies(items, 'a'), 3); assert.equal(countReplies(items, 'c'), 0); assert.equal(countReplies(items, 'x'), 2);
});
test('Comments folds only behind the switch and opens the thread you reply in', () => {
  const s = readFileSync(new URL('../src/screens/Micro.tsx', import.meta.url), 'utf8');
  assert.match(s, /features as any\)\.commentThreads === true\)/); assert.match(s, /foldOn && threadFolded\(/); assert.match(s, /if \(replyTo\) setOpenT/);
});
