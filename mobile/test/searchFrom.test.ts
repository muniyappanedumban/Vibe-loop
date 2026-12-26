// R187 §3: search opened from a place starts where that place is; from a profile, only that person's posts until cleared.
import { test } from 'node:test'; import assert from 'node:assert/strict'; import { readFileSync } from 'node:fs';
import { searchParams } from '../src/lib/searchFrom';
const s = readFileSync(new URL('../src/screens/SearchAll.tsx', import.meta.url), 'utf8');
test('each place starts on its tab', () => {
  assert.deepEqual(searchParams('flicks'), { tab: 'videos' }); assert.deepEqual(searchParams('drift'), { tab: 'posts' });
  for (const f of ['home', 'explore', 'stories'] as const) assert.deepEqual(searchParams(f), { tab: 'all' });
});
test('a profile carries its person, and only a profile does', () => {
  assert.deepEqual(searchParams('profile', { id: 'u1', name: 'Riya' }), { tab: 'all', author: 'u1', authorName: 'Riya' });
  assert.deepEqual(searchParams('home', { id: 'u1' }), { tab: 'all' });
});
test('the screen starts from the route and sends the author on every ask', () => {
  assert.match(s, /const place = route\?\.params\?\.tab \|\| route\?\.params\?\.author \? null : 'SearchAll'; const kv = useKept\(place, \{ q: '', tab: String\(route\?\.params\?\.tab \?\? 'all'\) \}\);/);   // the kept tab never wins over the one the link asked for
  assert.match(s, /useState\(String\(route\?\.params\?\.author \?\? ''\)\)/);
  assert.equal((s.match(/\$\{author \? `&author=\$\{encodeURIComponent\(author\)\}` : ''\}/g) ?? []).length, 2);
  assert.match(s, /onPress=\{\(\) => setAuthor\(''\)\}/); assert.match(s, /\[q, priv, on, tries, tab, author, bySort\]/);
});
