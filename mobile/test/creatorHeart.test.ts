// R72 creator heart (vibeloop8 1df194dd3, features.creatorHeart OFF): a small heart + the author's photo on comments the author liked.
import { test } from 'node:test'; import assert from 'node:assert/strict'; import { readFileSync } from 'node:fs';
const s = readFileSync(new URL('../src/screens/Micro.tsx', import.meta.url), 'utf8');
test('shown only with creatorHeart === true AND the server flag on the comment; the motion wrapper stays mounted', () => {
  assert.match(s, /\(c\.cfg\.features as any\)\.creatorHeart === true/); assert.doesNotMatch(s, /useFeature\('creatorHeart'\)/);
  assert.match(s, /<Mo motionKey="glow\.r72_glow_feed_creator_heart_badge" trigger=\{!!\(heartOn && c\.creatorHeart\)\}>\{heartOn && c\.creatorHeart \?/);
});
