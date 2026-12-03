// Owner bug 28 Nov (vibeloop9 J12): on an opened post, messages were not shown, an edit did not appear, and a delete left an empty page.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
const r = (f: string) => readFileSync(new URL('../' + f, import.meta.url), 'utf8');
test('results of Boost, Delete, Archive and Advertise are shown on every page, once', () => { assert.equal((r('App.tsx').match(/<FlashHost \/>/g) ?? []).length, 1); assert.doesNotMatch(r('src/screens/Social.tsx'), /<FlashHost \/>/); });
test('an opened post is read again when the person comes back to it, and left when it is deleted', () => {
  const s = r('src/screens/PostMedia.tsx'); const d = s.slice(s.indexOf('function PostDetailScreen'), s.indexOf('function CaptionsCard'));
  assert.match(d, /if \(!came\.current\) \{ came\.current = true; return; \}/); assert.match(d, /x\.map\[id\]\) === 'deleted'/); assert.match(d, /navigation\.goBack\(\)/);
});
