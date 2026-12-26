// Owner 24 Dec: the Find helper. The server searches the panel's own page list, so that list must never fall behind the menu.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { pagesText, saved } from '../scripts/helper-pages.mjs';
import { EXAMPLES, isHello, linkOf, say, valueNow, type Found, type Item } from '../src/helperTalk.ts';

const item = (d: Partial<Item>): Item => ({ kind: 'switch', id: 'games', name: 'Games', purpose: '', score: 1, ...d });
const found = (d: Partial<Found>): Found => ({ items: [], sure: true, want: null, meaning: true, ...d });

test('the page list on the server is the one in the menu', () => { assert.ok(saved() === pagesText(), 'admin_pages.json is old: run `npm run helper:pages` in admin/'); });
test('it says when it is not sure, and when it found nothing', () => {
  assert.match(say(found({})), /could not find/); assert.match(say(found({ sure: false, items: [item({})] })), /not sure/);
});
test('it says what pressing will do, and when there is nothing to press', () => {
  assert.match(say(found({ want: 'off', items: [item({ on: true })] })), /turn it off/); assert.match(say(found({ want: 'off', items: [item({ on: false })] })), /already off/);
  assert.doesNotMatch(say(found({ want: 'off', items: [item({ kind: 'page', id: 'gamesdesk' })] })), /Press/);
});
test('a value is shown in words, a link goes to the exact place', () => {
  assert.deepEqual([true, false, 0, '', [], ['a', 'b'], undefined].map(valueNow), ['On', 'Off', '0', 'Empty', 'Nothing chosen', '2 chosen', 'Empty']);
  assert.equal(linkOf(item({ kind: 'setting', id: 'limits.fileMaxMB' })), '#/userapp?q=limits.fileMaxMB'); assert.equal(linkOf(item({ kind: 'page', id: 'refunds' })), '#/refunds');
});
test('hello is a greeting, a question is not', () => { assert.ok(isHello('Hi!') && isHello('vanakkam') && !isHello('hi res photos') && EXAMPLES.every(x => !isHello(x))); });
