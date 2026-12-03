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
  assert.match(readFileSync(new URL('screens/Social.tsx', src), 'utf8'), /<FlatList key=\{fmode\} ref=\{pages\}/);      // each tab from its first Flick
  assert.match(readFileSync(new URL('screens/Social.tsx', src), 'utf8'), /shown\.current === x\.id\) return;[^\n]*\n[^\n]*scrollToOffset/);      // a swipe is never cut short
  assert.match(readFileSync(new URL('screens/Social.tsx', src), 'utf8'), /if \(viewableItems\?\.\[0\]\) shown\.current = [\s\S]*if \(!x\) shown\.current = null;/);      // nor is a fast fling, where nothing is in view for a moment
});
