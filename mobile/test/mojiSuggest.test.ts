// Emoji keyboard: our emojis and icons offered for the words being typed; icons written in text; staff's own words first.
import { test } from 'node:test'; import assert from 'node:assert/strict'; import { readFileSync } from 'node:fs';
import { adminWords, spaced, suggestMoji, type Offer } from '../src/lib/mojiSuggest';
import { MOJI_ICONS } from '../src/lib/mojiIcons'; import { mojiToText, parseMoji, plainText } from '../src/lib/mojiText';
import { VIBEMOJI } from '../src/lib/vibemoji'; import { BUBBLEMOJI } from '../src/chat/bubblemoji';
const ALL: Offer[] = [...VIBEMOJI.map(m => ({ key: `v${m.id}`, pack: 'vibe' as const, id: m.id, name: m.name, category: m.category })), ...BUBBLEMOJI.map(m => ({ key: `b${m.id}`, pack: 'bubble' as const, id: m.id, name: m.name, category: m.category })),
  ...MOJI_ICONS.map(m => ({ key: `i${m.id}`, pack: 'icon' as const, id: m.id, name: m.name, category: m.category, words: m.words }))];
const s = (t: string, o = {}) => suggestMoji(t, ALL, o); const icons = (t: string) => s(t).filter(m => m.pack === 'icon').map(m => m.name);
test('everyday words, English, Hindi and Hindi in English letters', () => {
  for (const [t, c] of [['Hi', 'Chatty'], ['hello', 'Chatty'], ['नमस्ते', 'Chatty'], ['I love you', 'Love'], ['pyaar', 'Love'], ['प्यार', 'Love'], ['bahut gussa', 'Fierce'], ['why?', 'Curious'], ['chai', 'Cozy'], ['धन्यवाद', 'Cheer']]) assert.ok(s(t).some(m => m.category === c), t);
  assert.deepEqual(icons('see you saturday'), ['Calendar', 'Look']); assert.ok(icons('birthday').includes('Gift')); assert.ok(icons('किताब').includes('Book')); assert.ok(icons('kahan ho').includes('Place')); });
test('while a word is typed it is guessed from three letters; a finished other word is not', () => {
  assert.ok(icons('sat').includes('Calendar')); assert.ok(!icons('sat ').includes('Calendar')); assert.deepEqual(s('sa').filter(m => m.pack === 'icon'), []); assert.deepEqual(s(''), []); assert.deepEqual(s('zzzq xkcdw'), []); });
test('the newest word counts most, both packs show, never more than asked, never one twice', () => {
  assert.equal(s('party then sad')[0].category, 'Feels'); const l = s('love'); assert.ok(l.length <= 14 && new Set(l.map(m => m.key)).size === l.length); assert.equal(s('love', { n: 5 }).length, 5);
  const c = s('calm'); assert.ok(c.some(m => m.pack === 'vibe') && c.some(m => m.pack === 'bubble')); });
test('a pack that is off offers nothing; a normal emoji finds ours', () => {
  assert.ok(suggestMoji('love', ALL.filter(m => m.pack === 'vibe')).every(m => m.pack === 'vibe')); assert.ok(s(String.fromCodePoint(0x1f602)).some(m => m.category === 'Silly')); });
test('staff words come first; broken ones are left out', () => {
  const admin = adminWords({ 'Vanakkam': ['b12', 'i5', 'x9', 7], bad: 'no', '': ['v1'] }); assert.deepEqual(admin, [['vanakkam', ['b12', 'i5']]]); assert.deepEqual(adminWords(null), []); assert.deepEqual(adminWords([1]), []);
  assert.deepEqual(s('vanakkam', { admin }).map(m => m.key), ['b12', 'i5']); assert.deepEqual(adminWords({ வணக்கம்: ['v3'] }).length, 1); assert.equal(s('வணக்கம்', { admin: adminWords({ வணக்கம்: ['v3'] }) })[0].key, 'v3'); });
test('those a person uses come before others of the same mood', () => { const last = VIBEMOJI.filter(m => m.category === 'Love').at(-1)!; assert.ok(s('crush', { mine: [`v${last.id}`] }).slice(0, 1).some(m => m.id === last.id)); });
test('an icon in text reads back, and an older app shows a normal emoji the server lets through', () => {
  for (const m of MOJI_ICONS) { const plain = String.fromCodePoint(m.cp), t = mojiToText('icon', m.id, 'Icons', plain); assert.ok((m.cp >= 0x1f300 && m.cp <= 0x1faff) || (m.cp >= 0x2600 && m.cp <= 0x27bf), m.name); assert.deepEqual(parseMoji(`a ${t}`), [{ text: 'a ' }, { moji: m.id, pack: 'icon', plain }], m.name); assert.equal(plainText(t), plain); }
  assert.deepEqual(MOJI_ICONS.slice(0, 5).map(m => m.name), ['Heart', 'Star', 'Fire', 'Gift', 'Music'], 'numbers are in sent messages: only add at the end'); });
test('a space after a word, none at the start or after a space', () => { assert.equal(spaced('Hi', 2, 'X'), ' X'); assert.equal(spaced('Hi ', 3, 'X'), 'X'); assert.equal(spaced('', undefined, 'X'), 'X'); assert.equal(spaced('नमस्ते', undefined, 'X'), ' X'); });
test('the admin page names the same icons in the same order', () => { const t = readFileSync(new URL('../../admin/src/pages/EmojiKeyboardAdmin.tsx', import.meta.url), 'utf8'); const l = /ICON_NAMES = \[(.*?)\];/.exec(t)![1]; assert.deepEqual([...l.matchAll(/'([^']+)'/g)].map(m => m[1]), MOJI_ICONS.map(m => m.name)); });
