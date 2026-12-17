// A dish on a post and the event plan: prices as typed, an address is needed, and the bar never runs over.
import test from 'node:test';
import assert from 'node:assert/strict';
import { NO_DISH, dishReady, paidPart, paise } from '../src/own/dishRules';
test('prices', () => { assert.deepEqual(['', '240', '₹2,400', '99.5', 'abc', '0'].map(paise), [null, 24000, 240000, 9950, undefined, undefined]); });
test('a dish needs its name and its link, the price is free to leave out', () => { const d = { title: 'Dum biryani', price: '', url: 'https://x.example/d/1' }; assert.deepEqual(dishReady(d), { title: 'Dum biryani', price: null, url: 'https://x.example/d/1' }); for (const bad of [NO_DISH, { ...d, url: 'http://x.example' }, { ...d, price: 'much' }, { ...d, title: 'a' }]) assert.equal(dishReady(bad), null); });
test('the bar of who paid', () => { assert.equal(paidPart(0, 0), 0); assert.equal(paidPart(3, 4), 0.75); assert.equal(paidPart(9, 4), 1); });
