import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
const read = (f: string) => readFileSync(f, 'utf8');
const s = read('src/components/MoodSearch.tsx');
test('posts by mood and colour: strict switches, the moods Make offers, a late or another account\'s answer dropped', () => {
  assert.match(s, /moodSearch === true/); assert.match(s, /e\?\.status === 404\) setNext\(null\); else setErr\(true\)/); assert.match(s, /colourSearch === true/); assert.match(s, /\/search\/mood\?m=/); assert.doesNotMatch(s, /feed\/v2/); assert.match(s, /mine === turn\.current && same\(who\)/);
  assert.match(s, /options=\{moods\}/);
  assert.match(read('src/screens/Connect.tsx'), /\{!k && glowShown\(\) \? <><MoodSearch navigation=\{navigation\} \/><ColourSearch navigation=\{navigation\} \/><\/> : null\}/);
});
test('an empty page with more behind it is skipped, five pages at most, and not after the person moved on', async () => {
  const src = s.slice(s.indexOf('export async function nextPosts'), s.indexOf('function Finder')).replace('export ', '');
  const { stripTypeScriptTypes } = await import('node:module') as any;
  const nextPosts = new Function(`${stripTypeScriptTypes(src)}; return nextPosts;`)();
  const run = async (full: number, wanted = () => true) => { let n = 0; const r = await nextPosts(async () => { n++; return { items: n === full ? [{ id: 'a' }] : [], next: 'c' + n }; }, null, wanted); return [n, r.items.length, r.next]; };
  assert.deepEqual(await run(1), [1, 1, 'c1']); assert.deepEqual(await run(3), [3, 1, 'c3']); assert.deepEqual(await run(99), [5, 0, 'c5']); assert.deepEqual(await run(99, () => false), [1, 0, 'c1']);
});
