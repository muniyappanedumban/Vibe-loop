import { test } from 'node:test';
import assert from 'node:assert/strict';
import { add, copy, move, readLayout, remove, setProp, show, words } from '../src/blueprintEdit.ts';

test('blocks: every change gives unique ids the server accepts and leaves the old list alone', () => {
  let b = add(add([], 'contentCard'), 'contentCard'); const first = b;
  assert.deepEqual(b.map(x => x.id), ['contentcard', 'contentcard-2']);
  b = copy(setProp(b, 0, 'postId', 'p1'), 0);
  assert.deepEqual(b.map(x => [x.id, x.props?.postId]), [['contentcard', 'p1'], ['contentcard-3', 'p1'], ['contentcard-2', undefined]]);
  assert.ok(b.every(x => /^[a-z0-9_-]{1,32}$/.test(x.id)));
  assert.deepEqual(move(b, 0, 1).map(x => x.id), ['contentcard-3', 'contentcard', 'contentcard-2']); assert.equal(move(b, 0, -1), b);
  assert.equal(show(b, 1, false)[1].visible, false); assert.equal(remove(b, 1).length, 2);
  assert.deepEqual(setProp(b, 0, 'postId', undefined)[0].props, {}); assert.deepEqual(first[0].props, {});
});
test('names are words', () => assert.equal(words('contentCard'), 'Content card'));
test('a layout the editor cannot show safely is refused, never changed', () => {
  const parts = { tabs: { glowOnly: false, props: { options: { type: 'labels', required: true, extra: 6 } } }, buttons: { glowOnly: false, props: { items: { type: 'buttons', required: true, extra: 4 } } } };
  const one = (b: unknown) => readLayout(JSON.stringify({ sections: [b] }), parts);
  for (const bad of ['', 'null', '[]', '{"sections":{"a":1}}', '{"sections":null}']) assert.equal(readLayout(bad, parts), null, bad);
  for (const bad of [null, 5, { id: 'a', component: '' }, { id: 'a', component: 7 }, { component: 'tabs' }, { id: 'a', component: 'tabs', props: { options: 'x' } }, { id: 'a', component: 'tabs', props: { options: [null] } },
    { id: 'a', component: 'buttons', props: { items: {} } }, { id: 'a', component: 'buttons', props: { items: [null] } }]) assert.equal(one(bad), null, JSON.stringify(bad));
  assert.equal(readLayout('{"title":"T"}', parts)?.blocks.length, 0); assert.equal(one({ id: 'a', component: 'constructor' })?.blocks.length, 1); assert.equal(words(''), '');
});
