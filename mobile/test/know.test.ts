import test from 'node:test'; import assert from 'node:assert/strict';
import { add, ownName, readFinds, split, together, type Find } from '../src/engines/knowRules.ts';
test('names of the files become names for people', () => {
  assert.deepEqual(split('Pavo cristatus (Indian Peafowl)'), { name: 'Indian Peafowl', latin: 'Pavo cristatus' }); assert.deepEqual(split('Tagetes lunulata ()'), { name: 'Tagetes lunulata', latin: 'Tagetes lunulata' });
  assert.deepEqual(split('water bottle'), { name: 'Water bottle', latin: '' }); assert.deepEqual(split('drum, membranophone, tympan'), { name: 'Drum', latin: '' });
});
test('one look is no name; a few that agree are; nothing known is said as such', () => {
  const m: [string, number][] = [['Acridotheres tristis (Common Myna)', 0.8]]; assert.equal(together([m]).state, 'looking'); const r = together([m, m, m]); assert.equal(r.state, 'sure'); assert.equal(r.list[0]!.name, 'Common Myna'); assert.equal(r.list[0]!.sure, 0.8);
  assert.equal(together([m, [], []]).state, 'maybe'); assert.equal(together([m, [], [], []]).state, 'none'); assert.equal(together([[['background', 0.99]], [['background', 0.99]], [['background', 0.99]]]).state, 'none'); assert.equal(together([[], [], []]).state, 'none');
  assert.equal(together([m, m, [['a b', 0.9]], [['a b', 0.9]], [['a b', 0.9]], [['a b', 0.9]]]).list[0]!.name, 'A b');      // the thing changed: the old looks are gone
});
test('Indian names where we are sure of them, in all eight languages', () => { assert.equal(ownName('Pavo cristatus', 'ta'), 'மயில்'); assert.equal(ownName('Pavo cristatus', 'en'), null); assert.equal(ownName('Ara macao', 'hi'), null); for (const l of ['hi', 'ta', 'te', 'kn', 'ml', 'bn', 'mr', 'gu']) assert.ok(ownName('Mimosa pudica', l)); });
test('the finds: each once, the newest first, no more than allowed', () => { const f = (name: string, at: number): Find => ({ k: 'birds', name, latin: '', at }); const l = add(add(add([], f('a', 1), 2), f('b', 2), 2), f('a', 3), 2); assert.deepEqual(l.map(x => [x.name, x.at]), [['a', 3], ['b', 2]]); assert.equal(add(l, f('c', 4), 2).length, 2); assert.deepEqual(readFinds([{ k: 'x' }, null, f('a', 1)]), [f('a', 1)]); });
