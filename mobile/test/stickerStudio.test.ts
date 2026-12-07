// V2 sticker studio: a sticker survives the trip as text; anything else is never drawn as one.
import { test } from 'node:test'; import assert from 'node:assert/strict';
import { addMine, cleanMine, customToken, MAX_MINE, MAX_WORDS, PAINTS, parseCustom, tidy, wordSize } from '../src/lib/stickerRules';
import { contrast } from '../src/lib/contrast';
test('every script and symbol comes back as sent', () => { for (const words of ['Vanakkam!', 'வணக்கம் 🙏', 'a.b]] [[c', '100% yes', '%5D %25', 'ക്‍ഷ', '👨‍👩‍👧']) assert.deepEqual(parseCustom(customToken({ shape: 1, paint: 2, words })), { shape: 1, paint: 2, words }); });
test('the words stay readable in the message', () => { assert.equal(customToken({ shape: 0, paint: 3, words: 'வணக்கம் bad word' }), '[[s:0.3.வணக்கம் bad word]]'); });
test('bad tokens are plain text', () => { for (const t of ['[[s:9.0.a]]', '[[s:0.9.a]]', '[[s:0.0.]]', '[[s:0.0. ]]', '[[s:0.0.\u200b\u200b]]', '[[s:0.0.\u200d]]', 'hi [[s:0.0.a]]', '[[s:0.0.\u00ad\u3164]]', '[[b:12]]']) assert.equal(parseCustom(t), null, t); });
test('words: direction tricks out, emoji never cut, limit kept', () => { assert.equal(tidy('a‮b\nc'), 'a b c'); assert.equal(tidy('🙏'.repeat(40)), '🙏'.repeat(MAX_WORDS)); assert.equal(tidy('a\ud83d'), 'a'); customToken({ shape: 0, paint: 0, words: '\ud83dx' }); assert.ok(parseCustom(customToken({ shape: 0, paint: 0, words: 'வ'.repeat(40) }))); });
test('the saved list: newest first, once each, capped, damage dropped', () => { const a = { shape: 0, paint: 0, words: 'a' }, b = { ...a, words: 'b' }; assert.deepEqual(addMine([b, a], a), [a, b]); assert.deepEqual(cleanMine([a, null, { shape: 77 }]), [a]); assert.equal(cleanMine(Array(99).fill(a)).length, MAX_MINE); });
test('every colour pair is readable', () => { for (const [bg, ink] of PAINTS) assert.ok(contrast(bg, ink) >= 4.5, bg); });

test('the longest word fits on one line, short words keep their size', () => {
  assert.equal(wordSize('hi all', false), 0.17); assert.equal(wordSize('a b c d', true), 1.15 / 7);
  for (const w of ['Vanakkam', 'x'.repeat(MAX_WORDS)]) assert.ok(wordSize(w, false) * w.length * 0.62 <= 0.76, w);
});
