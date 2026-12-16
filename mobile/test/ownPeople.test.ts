import test from 'node:test';
import assert from 'node:assert/strict';
import { foodLine, lostText, nextTimes, NONE, paise, stepOf, togetherText, type Together } from '../src/lib/ownPeople';
import { isOver, stateWord } from '../src/lib/onetapRules';
const t = (_: string, en: string) => en;
test('food choices in one line; nothing written gives nothing', () => {
  assert.equal(foodLine(NONE.food, t), ''); assert.equal(foodLine(null, t), '');
  assert.equal(foodLine({ eats: 'veg', no: ['onion', 'unknown'], spice: 'mild', text: ' soft food ' }, t), 'Vegetarian, No onion, Less spicy, soft food');
});
test('the list for the one who orders has every person and only amounts that were typed', () => {
  const o = { place: 'Biryani House', rows: [{ id: 'a', name: 'Riya', mine: true, text: '1 dosa', amount: 9000 }, { id: 'b', name: 'Dev', mine: false, text: 'tea', amount: null }] } as unknown as Together;
  assert.equal(togetherText(o, t, p => `₹${p / 100}`), 'Biryani House\nRiya: 1 dosa (₹90)\nDev: tea'); assert.match(togetherText({ ...o, place: '', rows: [] }, t, String), /Nobody/);
});
test('rupees to paise, and no guess for other words', () => { assert.equal(paise('₹1,240.50'), 124050); assert.equal(paise('40'), 4000); for (const x of ['', 'abc', '-4', '1.234', '99999999']) assert.equal(paise(x), null, x); });
test('times to choose stay today', () => { const late = new Date(2026, 11, 16, 23, 5).getTime(), noon = new Date(2026, 11, 16, 12, 0).getTime(); assert.equal(nextTimes(noon).length, 4); assert.ok(nextTimes(noon)[0] >= noon + 600_000); assert.ok(nextTimes(late).every(x => new Date(x).getDate() === 16)); });
test('the message about a lost thing says only what is known', () => { const m = lostText({ what: 'Bag', text: 'blue', when: '', ref: null }, t); assert.match(m, /Bag, blue/); assert.doesNotMatch(m, /My ride|Number/); });
test('steps, and a link is not waiting for an answer', () => { assert.equal(stepOf('on_the_way'), 3); assert.equal(stepOf('cancelled'), null); assert.equal(stepOf('unknown'), null); assert.ok(isOver('link') && isOver('delivered')); assert.equal(stateWord('link'), 'Follow it there'); });
