// R95: @mention suggestions in comments, OFF unless features.mentionSuggest is on.
import { test } from 'node:test'; import assert from 'node:assert/strict'; import { readFileSync } from 'node:fs';
import { mentionQuery, applyMention } from '../src/lib/mentions';
test('finds only a trailing @word', () => {
  assert.equal(mentionQuery('hi @pri'), 'pri'); assert.equal(mentionQuery('@a.b_c'), 'a.b_c');
  assert.equal(mentionQuery('hi @pri there'), null); assert.equal(mentionQuery('mail a@b'), null); assert.equal(mentionQuery('hi @'), null);
});
test('replaces the trailing @word with the handle', () => {
  assert.equal(applyMention('hi @pri', '@priya'), 'hi @priya '); assert.equal(applyMention('@pr', 'priya'), '@priya ');
});
test('Comments asks the server only behind the switch', () => {
  const s = readFileSync(new URL('../src/screens/Micro.tsx', import.meta.url), 'utf8');
  assert.match(s, /features as any\)\.mentionSuggest === true\)/); assert.match(s, /mentionOn && mq/);
});
