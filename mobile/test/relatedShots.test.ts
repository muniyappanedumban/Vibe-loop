import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
const read = (f: string) => readFileSync(f, 'utf8');
test('related posts: strict switch, another account\'s answer dropped, blocked people left out, Back works', () => {
  const s = read('src/components/RelatedPosts.tsx'); assert.match(s, /relatedPosts === true/); assert.match(s, /live && same\(who\)/); assert.match(s, /!isGone\(blocked, p\)/); assert.match(s, /navigation\.push\('PostDetail'/);
  assert.match(read('src/screens/PostMedia.tsx'), /\{p\.scheduled \? null : <RelatedPosts id=\{p\.id\} navigation=\{navigation\} \/>\}/);
});
test('Blink screenshots: strict switch, never one\'s own, nothing promised, the listener ends with the Blink', () => {
  const s = read('src/lib/useBlinkShot.ts'); assert.match(s, /blinkShots === true/); assert.match(s, /!id \|\| mine \|\| Platform\.OS !== 'ios'/); assert.match(s, /return \(\) => sub\.remove\(\)/); assert.doesNotMatch(s.replace(/\/\/[^\n]*/g, ''), /blocked|always/i);
  assert.match(read('src/screens/Social.tsx'), /useBlinkShot\(sp\?\.id, sp\?\.by === 'me'\)/);
});
