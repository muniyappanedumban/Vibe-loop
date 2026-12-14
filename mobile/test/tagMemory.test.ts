// L1633 hashtag memory (features.tagMemory, OFF): hashtags used before are offered again on the make screen; kept on the phone per account.
import { test } from 'node:test'; import assert from 'node:assert/strict'; import { readFileSync } from 'node:fs';
import { MAX_TAGS, addTag, hashtagsIn, offerTags, readTags, withTags } from '../src/lib/tagMemoryList';
const r = (p: string) => readFileSync(new URL('../' + p, import.meta.url), 'utf8');

test('hashtags only, lower case, each once', () => assert.deepEqual(hashtagsIn('Chai #Monsoon @riya #monsoon #Pune'), ['#monsoon', '#pune']));
test('a post puts its hashtags first, nothing twice, at most MAX_TAGS', () => {
  assert.deepEqual(withTags(['#pune', '#food'], 'new #chai #pune'), ['#chai', '#pune', '#food']);
  const many = Array.from({ length: 20 }, (_, i) => `#t${i}`);
  assert.equal(withTags(many, '#x').length, MAX_TAGS);
});
test('offers only what the caption lacks; a tap adds it at the end if it fits', () => {
  assert.deepEqual(offerTags(['#chai', '#pune'], 'hello #Chai'), ['#pune']);
  assert.equal(addTag('hello  ', '#pune', 200), 'hello #pune');
  assert.equal(addTag('', '#pune', 200), '#pune');
  assert.equal(addTag('abc', '#pune', 5), 'abc');
});
test('a damaged store reads as empty; only real hashtags are read back', () => {
  assert.deepEqual(readTags('{'), []);
  assert.deepEqual(readTags(JSON.stringify(['#ok', 'nope', 5, '#a'])), ['#ok']);
});
test('Studio offers them only with tagMemory exactly true and hashtags on; stored per account and forgotten with it', () => {
  const s = r('src/screens/Studio.tsx'), m = r('src/lib/tagMemory.ts');
  assert.match(s, /const tagMemOn = useSwitch\('tagMemory'\) && hashOn;/);
  assert.match(s, /const tagOffer = tagMemOn \? offerTags\(myTags, text\)\.slice\(0, 8\) : \[\];/);
  assert.match(s, /if \(tagMemOn\) \{ const next = withTags\(myTags, text\); setMyTags\(next\); saveTags\(tagAccount, next\); \}/);
  assert.match(m, /vl\.tags\.recent\.\$\{account \|\| '-'\}/);
  assert.match(m, /onForgetAccount\(id => \{ AsyncStorage\.removeItem\(tagKey\(id\)\)/);
});
