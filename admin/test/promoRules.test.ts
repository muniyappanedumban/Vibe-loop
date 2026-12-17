import { test } from 'node:test'; import assert from 'node:assert/strict'; import { extraBody, extraOf, frameAt, shopAt, toggle, wordsAt } from '../src/promoRules';
const p = { format: 'card', surfaces: ['home'], style: {}, segment: { countries: [], adultsOnly: false }, perUserDaily: 3 };
test('an untouched promotion is sent back unchanged', () => { assert.deepEqual(extraBody(extraOf(p)), p); });
test('frames go only with a story or carousel; all day is no hour rule', () => {
  const x = { ...extraOf(p), format: 'story', style: { frames: [{ url: '/media/a.jpg', kind: 'image' }] }, segment: { hours: [0, 24] } };
  assert.equal(extraBody(x).style.frames?.length, 1); assert.equal(extraBody(x).segment.hours, undefined);
  assert.equal(extraBody({ ...x, format: 'card' }).style.frames, undefined); assert.deepEqual(extraBody({ ...x, segment: { hours: [8, 22] } }).segment.hours, [8, 22]);
  assert.equal(frameAt(x, 0, { title: 'One' }).style.frames?.[0].title, 'One'); assert.deepEqual(toggle(['a'], 'a'), []); assert.deepEqual(toggle(['a'], 'b'), ['a', 'b']);
});
test('a language version is switched off when its words change, and an empty one goes away', () => {
  const x = wordsAt(extraOf(p), 'ta', { title: 'Vanakkam' }); assert.equal(x.style.words?.ta.on, false);
  const on = wordsAt(x, 'ta', { on: true }); assert.equal(on.style.words?.ta.on, true); assert.equal(wordsAt(on, 'ta', { text: 'New' }).style.words?.ta.on, false);
  assert.deepEqual(wordsAt(x, 'ta', { title: ' ' }).style.words, {});
});

test('a place in the shop is one place', () => {
  const s = { id: 'home_top', name: 'Top', surface: 'shophome', on: false }; const a = shopAt({ ...extraOf(p), surfaces: ['home', 'feed'] }, s);
  assert.deepEqual([a.surfaces, a.style.slot], [['shophome'], 'home_top']); assert.deepEqual([shopAt(a, s).surfaces, shopAt(a, s).style.slot], [['home'], undefined]);
});
