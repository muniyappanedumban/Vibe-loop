// Owner 24 Dec: a part that is off is turned on where it is met, together with what it needs.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { claim, forgetClosed, leftOver, noteClosed, noteOpen, pathsOf } from '../src/switchedOff.ts';
import { offNeeds } from '../src/switchState.ts';
import { HELP } from '../src/nav.ts';
import { NEXT } from '../src/pageIntro.ts';

test('a closed answer is remembered with its switch until it opens or the page changes', () => {
  noteClosed('/admin/tax/report?month=1', 'taxRules'); noteClosed('/admin/tax/file', 'taxFile');
  assert.deepEqual(pathsOf('taxRules'), ['/admin/tax/report?month=1']); noteOpen('/admin/tax/report?month=2'); assert.deepEqual(pathsOf('taxRules'), []);
  assert.deepEqual(pathsOf('taxFile'), ['/admin/tax/file']); forgetClosed(); assert.deepEqual(pathsOf('taxFile'), []);
});
test('the end card lists only switches that have no button on the page yet', () => {
  assert.deepEqual(leftOver({ closed: { '/a': 'one', '/b': 'two', '/c': 'two' }, shownHere: { one: 1 } }), ['two']);
  const drop = claim('one'); drop(); assert.deepEqual(leftOver({ closed: { '/a': 'one' }, shownHere: { one: 0 } }), ['one']);
});
test('what a switch needs comes with it, also through another one, never the sealed chats', () => {
  const reg = [{ key: 'a', dependsOn: ['b', 'sealed'] }, { key: 'b', dependsOn: ['c', 'a'] }, { key: 'c' }];
  assert.deepEqual(offNeeds('a', reg, () => false), ['b', 'c']); assert.deepEqual(offNeeds('a', reg, k => k === 'b'), []); assert.deepEqual(offNeeds('zz', reg, () => false), []);
});
test('the words on top of a page have no code in them', () => {
  for (const [k, t] of [...Object.entries(HELP), ...Object.entries(NEXT)]) assert.doesNotMatch(t, /features\.\w|\b(?!LoopVib|LifeReel|VibeMoji|TimeBox)[a-z]+[A-Z][a-z]+|[a-z]_[a-z]|\bOFF\b|\bAPI\b(?! is switched)/, `${k}: ${t}`);
  const app = readFileSync(new URL('../src/App.tsx', import.meta.url), 'utf8'); assert.ok(app.includes('className="pagewhy"')); assert.ok(app.includes("'vl-said'"));
});
