// The browser's list wraps every page when pagingEnabled is set, so a page measures its place as 0: without getItemLayout only the first Flick ever plays.
import { test } from 'node:test'; import assert from 'node:assert/strict'; import { readFileSync, readdirSync } from 'node:fs';
import { pageAt } from '../src/lib/flickPage';
const src = new URL('../src/', import.meta.url);
test('every list that swipes page by page and watches what is in view says where its pages are', () => {
  let seen = 0;
  for (const f of readdirSync(src, { recursive: true }) as string[]) if (f.endsWith('.tsx'))
    for (const tag of readFileSync(new URL(f, src), 'utf8').split('<FlatList').slice(1).map(x => x.split('renderItem=')[0]))
      if (/\bpagingEnabled\b/.test(tag) && /onViewableItemsChanged/.test(tag)) { seen++; assert.match(tag, /getItemLayout=/, f); }
  assert.ok(seen > 0);
});
test('a Flick that takes the place in view without a swipe starts too', () => {
  assert.deepEqual([pageAt(0, 0), pageAt(0, 5), pageAt(4, 5), pageAt(4, 2)], [0, 0, 4, 1]);
  assert.match(readFileSync(new URL('screens/Social.tsx', src), 'utf8'), /onView\(\{ viewableItems: x \? \[\{ item: x, index: i \}\] : \[\] \}\); \}, \[hereId\]\)/);
  const t = readFileSync(new URL('screens/Social.tsx', src), 'utf8'); assert.match(t, /<FlatList key=\{fmode\} data=\{withAd\} keyExtractor=\{pageKey\}/);      // each tab from its first Flick
  assert.match(t, /Platform\.OS === 'web' \? String\(i\) : p\.id/); assert.match(t, /<SponsoredPage key=\{p0\.id\}/); assert.match(t, /<Pressable key=\{p\.id\} \{\.\.\.HOLDS\}/);      // a page stays in its place, and no Flick takes over another one's player
});
test('a video stopped before it started is no crash; any other lost error still is', () => {
  const s = readFileSync(new URL('lib/crash.ts', src), 'utf8'); const f = new Function('e', `return (${s.match(/const playStopped = \(e: any\) => (.*);/)![1]})`);
  assert.ok(f({ name: 'AbortError', message: 'The play() request was interrupted by a call to pause().' })); assert.ok(!f({ name: 'AbortError', message: 'signal is aborted' }) && !f({ name: 'TypeError', message: 'x' }) && !f(undefined));
  assert.match(s, /if \(!playStopped\(ev\?\.reason\)\) report/);
});
