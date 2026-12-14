// Emoji keyboard (owner, 4 Dec): drawn emojis inside text, with the normal emoji for older apps; search in English and Hindi; recent, favourites, packs.
import { test } from 'node:test'; import assert from 'node:assert/strict';
import { toBox, fromBox, mojiToText, parseMoji, plainText, plainFor, insertAt, deleteBefore } from '../src/lib/mojiText';
import { mojiMatches } from '../src/lib/mojiSearch';
import { cleanKeys, fromKey, keyOf, packOrder, shownPacks, toggleKey, useKey, MAX_KEY_FAVS, MAX_RECENT } from '../src/lib/mojiKeyRules';
import { VIBEMOJI } from '../src/lib/vibemoji'; import { BUBBLEMOJI } from '../src/chat/bubblemoji';

const EMO = /^\p{Extended_Pictographic}$/u;
test('a drawn emoji is a normal emoji plus invisible tags, and reads back', () => {
  const v = VIBEMOJI[41], s = mojiToText('vibe', v.id, v.category);
  assert.ok(s.startsWith(plainFor(v.category))); assert.ok(EMO.test(plainFor(v.category)));
  assert.equal([...s].slice(1).every(c => c.codePointAt(0)! >= 0xe0000 && c.codePointAt(0)! <= 0xe007f), true, 'everything after the emoji is a tag letter');
  assert.deepEqual(parseMoji(`hi ${s}!`), [{ text: 'hi ' }, { moji: 42, pack: 'vibe', plain: plainFor(v.category) }, { text: '!' }]);
  const b = mojiToText('bubble', 1000, BUBBLEMOJI[999].category); assert.deepEqual(parseMoji(b + b), [{ moji: 1000, pack: 'bubble', plain: plainFor(BUBBLEMOJI[999].category) }, { moji: 1000, pack: 'bubble', plain: plainFor(BUBBLEMOJI[999].category) }]);
});
test('every mood has its own normal emoji for older apps', () => {
  for (const c of new Set([...VIBEMOJI, ...BUBBLEMOJI].map(m => m.category))) assert.ok(EMO.test(plainFor(c)), c);
});
test('without the keyboard, text reads as the normal emoji', () => {
  const s = 'ok ' + mojiToText('vibe', 7, 'Love'); assert.equal(plainText(s), 'ok ' + plainFor('Love'));
  assert.equal(plainText('plain text'), 'plain text'); assert.deepEqual(parseMoji(''), []);
});
test('nothing that is not a drawn emoji becomes one', () => {
  assert.equal(mojiToText('vibe', 0, 'Joy'), ''); assert.equal(mojiToText('vibe', 1001, 'Joy'), ''); assert.equal(mojiToText('vibe', 1.5, 'Joy'), '');
  const tagged = (n: string) => plainFor('Joy') + [...('v' + n)].map(c => String.fromCodePoint(0xe0000 + c.charCodeAt(0))).join('') + String.fromCodePoint(0xe007f);
  assert.deepEqual(parseMoji(tagged('0')), [{ text: tagged('0') }]); assert.deepEqual(parseMoji(tagged('5000')), [{ text: tagged('5000') }]);
  // a flag of a region (black flag + tag letters) is left alone
  const flag = String.fromCodePoint(0x1f3f4, 0xe0067, 0xe0062, 0xe0065, 0xe006e, 0xe0067, 0xe007f); assert.deepEqual(parseMoji(flag), [{ text: flag }]);
});
test('the emoji goes in at the cursor, and backspace takes it out whole', () => {
  const e = mojiToText('bubble', 12, 'Cozy');
  const r = insertAt('ab', { start: 1, end: 1 }, e); assert.equal(r.text, 'a' + e + 'b'); assert.equal(r.cursor, 1 + e.length);
  assert.deepEqual(insertAt('abc', { start: 1, end: 3 }, 'X'), { text: 'aX', cursor: 2 }); assert.deepEqual(insertAt('ab', undefined, 'X'), { text: 'abX', cursor: 3 });
  assert.deepEqual(deleteBefore(r.text, r.cursor), { text: 'ab', cursor: 1 });
  assert.deepEqual(deleteBefore('ab', 2), { text: 'a', cursor: 1 }); assert.deepEqual(deleteBefore('', 0), { text: '', cursor: 0 });
});
test('search in English and Hindi', () => {
  const love = { name: 'Sunny Beam', category: 'Love' };
  for (const q of ['', 'love', 'Sunny', 'sun', 'pyaar', 'प्यार', 'दिल', 'heart sunny']) assert.equal(mojiMatches(love, q), true, q);
  for (const q of ['angry', 'गुस्सा', 'love angry']) assert.equal(mojiMatches(love, q), false, q);
  assert.equal(mojiMatches({ name: 'Tidal Blurb', category: 'Curious' }, 'सोच'), true);
  assert.equal(mojiMatches({ name: 'x', category: 'Fierce' }, 'नाराज़'), true);   // with or without the nukta
  assert.ok(VIBEMOJI.filter(m => mojiMatches(m, 'khush')).length > 50);
});
test('recent and favourites keep their length and order', () => {
  let r: string[] = []; for (let i = 1; i <= 40; i++) r = useKey(r, keyOf('vibe', i)); assert.equal(r.length, MAX_RECENT); assert.equal(r[0], 'v40');
  assert.deepEqual(useKey(['v1', 'b2'], 'b2'), ['b2', 'v1']);
  let f: string[] = []; for (let i = 1; i <= 50; i++) f = toggleKey(f, keyOf('bubble', i)); assert.equal(f.length, MAX_KEY_FAVS); assert.equal(toggleKey(f, 'b40').includes('b40'), false);
  assert.deepEqual(cleanKeys(['v1', 'v1', 'x', 'b1001', 'b0', 7, 'b3'], 10), ['v1', 'b3']); assert.deepEqual(cleanKeys('no', 3), []);
  assert.deepEqual(fromKey('b1000'), { pack: 'bubble', id: 1000 }); assert.equal(fromKey('v01'), null);
});
test('packs: what staff left on, never none; the app\'s own first', () => {
  assert.deepEqual(shownPacks(['bubble']), ['bubble']); assert.deepEqual(shownPacks([]), ['vibe', 'bubble', 'icon']); assert.deepEqual(shownPacks(undefined), ['vibe', 'bubble', 'icon']); assert.deepEqual(shownPacks(['x']), ['vibe', 'bubble', 'icon']);
  assert.deepEqual(packOrder(['vibe', 'bubble'], true), ['bubble', 'vibe']); assert.deepEqual(packOrder(['vibe', 'bubble', 'icon'], false), ['vibe', 'bubble', 'icon']);
});
test('the text box never holds a tag letter (iOS 26 draws them as "?"), and what is sent is the same as before', () => {
  for (const [pack, id, cat] of [['vibe', 1, 'Joy'], ['bubble', 1000, 'Chatty'], ['icon', 39, 'Icons']] as const) {
    const m = mojiToText(pack, id, cat), t = `Hi ${m}${m} प्यार \u2764\uFE0F ok`, b = toBox(t);
    assert.doesNotMatch(b, /[\u{E0000}-\u{E007F}]/u); assert.equal(b.length, t.length); assert.equal(fromBox(b), t); assert.equal(toBox(fromBox(b)), b);
  }
  assert.equal(fromBox('plain \u2764\uFE0F text'), 'plain \u2764\uFE0F text'); assert.equal(toBox(''), '');
});
