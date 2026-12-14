// R71 #71 Hinglish typing help: rules + word list on the phone, suggestion only, OFF unless features.hinglishTyping === true.
import { test } from 'node:test'; import assert from 'node:assert/strict'; import { readFileSync } from 'node:fs';
import { byRules, suggest, apply, isRomanWord, WORDS } from '../src/lib/hinglish.ts';
import { untr } from './untr';
import * as __fs from 'node:fs';
const __RFS = (path: Parameters<typeof __fs.readFileSync>[0], _enc?: unknown) => untr(String(__fs.readFileSync(path, 'utf8')));   // English text whether or not extract-strings ran

test('letter rules: vowels, matras, joined consonants, final schwa dropped', () => {
  assert.equal(byRules('dil'), 'दिल'); assert.equal(byRules('ghar'), 'घर'); assert.equal(byRules('dost'), 'दोस्त');
  assert.equal(byRules('aap'), 'आप'); assert.equal(byRules('bharat'), 'भरत'); assert.equal(byRules('pyaar'), 'प्यार');
});
test('the word list wins over the rules', () => { assert.equal(suggest('namaste')!.to, 'नमस्ते'); assert.equal(suggest('Kya')!.to, 'क्या'); assert.equal(WORDS.main, 'मैं'); });
test('only the last plain word; numbers, links and odd text are left alone', () => {
  assert.deepEqual(suggest('kal milte hai'), { from: 'hai', to: 'है' });
  assert.equal(suggest('see you at 5'), null); assert.equal(suggest('http://x.in/'), null); assert.equal(suggest('a'), null); assert.equal(isRomanWord('x'.repeat(21)), false);
});
test('applying swaps the last word only', () => { const s = suggest('main ghar')!; assert.equal(apply('main ghar', s), 'main घर'); assert.equal(apply('changed', s), 'changed'); });
test('chat composer: OFF unless the switch is exactly true; never sent anywhere', () => {
  const c = __RFS(new URL('../src/chat/screens/Chats.tsx', import.meta.url), 'utf8');
  assert.match(c, /features\.hinglishTyping === true/);
  const lib = __RFS(new URL('../src/lib/hinglish.ts', import.meta.url), 'utf8'); assert.ok(!/import|fetch|call\(/.test(lib.replace(/^\/\/.*$/gm, '')));
});
test('an everyday English word gets no Hindi spelling; a word that is also Hindi still does', async () => {
  const { suggest: s, ENGLISH, WORDS: W } = await import('../src/lib/hinglish'); assert.equal(s('See you on Saturday'), null); assert.equal(s('Happy'), null);
  assert.ok(s('main')); assert.ok(s('pyaar')); for (const w of Object.keys(W)) assert.ok(!ENGLISH.has(w), w);
});
