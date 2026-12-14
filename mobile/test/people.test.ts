import test from 'node:test';
import assert from 'node:assert/strict';
import { numberIn, peopleRows, wordOf } from '../src/chat/people';
const p = (id: string, name = id) => ({ id, name, handle: '@' + id });
test('friends first, then people I follow, then search; each once and never me', () => {
  const r = peopleRows({ me: 'me', q: '', friends: [p('b'), p('a')], following: [p('a'), p('c'), p('me')], found: [p('c'), p('me'), p('z')] });
  assert.deepEqual(r.known.map(x => x.id), ['a', 'b', 'c']); assert.deepEqual(r.others.map(x => x.id), ['z']);
});
test('typing narrows the people I know by name or @ID, with or without the @', () => {
  const o = { me: 'me', friends: [p('asha1', 'Asha'), p('ravi', 'Ravi')], following: [], found: [] };
  assert.deepEqual(peopleRows({ ...o, q: '@ASHA' }).known.map(x => x.id), ['asha1']); assert.deepEqual(peopleRows({ ...o, q: 'rav' }).known.map(x => x.id), ['ravi']); assert.equal(wordOf(' @@Ab '), 'ab');
});
test('only a whole phone number is looked up as a number', () => {
  assert.equal(numberIn('+91 98765 43210'), '+91 98765 43210'); assert.equal(numberIn('98765'), null); assert.equal(numberIn('asha9876543210'), null); assert.equal(numberIn('@9876543210'), null);
});
test('people who are in the group already are not offered', () => {
  const r = peopleRows({ me: 'me', q: '', friends: [p('a'), p('b')], following: [], found: [p('c')], hide: ['a', 'c'] }); assert.deepEqual([r.known.map(x => x.id), r.others], [['b'], []]);
});
