import { test } from 'node:test';
import assert from 'node:assert/strict';
import { fillHook, withHook } from '../src/lib/hookTemplates.ts';

test('fills {topic} safely and caps', () => {
  assert.equal(fillHook('Love {topic}?', '<b>chai</b>{x}'), 'Love bchai/bx?');
  assert.equal(fillHook('{topic}', ''), 'this');
  assert.ok(fillHook('{topic} {topic}', 'y'.repeat(500)).length <= 80);
  assert.equal(fillHook('About {topic}?', 'Mumbai\nstreet food'), 'About Mumbai street food?');
});

test('hook is a 3 s caption from the trim start and replaces the earlier hook', () => {
  const one = withHook([{ text: 'mine', align: 'center', at: 5, style: 'pop' }], 'Hi', 2, { style: 'question' });
  assert.deepEqual(one[0], { text: 'Hi', align: 'center', at: 2, until: 5, style: 'clean' });
  const two = withHook(one, 'Yo', 0, { style: 'bold-caption' });
  assert.equal(two.length, 2); assert.equal(two[0].text, 'Yo');
  assert.equal(withHook(two, '', 0, { style: 'reveal' }).length, 1);
});
