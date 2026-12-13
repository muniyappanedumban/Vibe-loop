import { test } from 'node:test';
import assert from 'node:assert/strict';
import { fault, move, newId, tidy, toSave, vibeStageOn, type Scene, type Show } from '../src/lib/vibeStage.ts';

const sc = (id: string, kind: Scene['kind'] = 'talk', options: string[] = []): Scene => ({ id, kind, title: `Scene ${id}`, note: '', options });
const show = (...scenes: Scene[]): Show => ({ id: 's1', title: 'My show', scenes });
test('off unless the switch is exactly true', () => { assert.equal(vibeStageOn({}), false); assert.equal(vibeStageOn({ vibeStage: 'yes' }), false); assert.equal(vibeStageOn({ vibeStage: true }), true); });
test('a choice that no longer points forward is dropped when scenes move or go', () => {
  const s = [sc('a', 'choose', ['b', 'c']), sc('b'), sc('c')];
  assert.deepEqual(move(s, 0, 1)[1].options, ['c']); assert.deepEqual(tidy([s[0], s[2]])[0].options, ['c']); assert.equal(move(s, 0, -1), s);
});
test('the first fault is named, and a good order has none', () => {
  assert.equal(fault({ ...show(sc('a')), title: 'x' }).what, 'title'); assert.equal(fault(show()).what, 'empty');
  assert.deepEqual(fault(show(sc('a'), { ...sc('b'), title: ' ' })), { what: 'sceneTitle', at: 1 });
  assert.equal(fault(show(sc('a', 'vote', ['Yes', 'yes ']))).what, 'options'); assert.equal(fault(show(sc('a', 'choose', ['b']), sc('b'))).what, 'choices');
  assert.equal(fault(show(sc('a', 'choose', ['b', 'c']), sc('b'), sc('c'))).what, null);
});
test('only filled answers are sent, and none for words or questions', () => {
  assert.deepEqual(toSave(show(sc('a', 'vote', ['Yes ', '', 'No']), sc('b', 'ask', ['x']))).scenes.map(s => s.options), [['Yes', 'No'], []]);
  assert.equal(newId(['s1', 's3']), 's2');
});
