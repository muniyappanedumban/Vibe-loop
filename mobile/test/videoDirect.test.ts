import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { videoPost } from '../src/lib/viewerSet';
import { STORY_GROUND, STORY_PREVIEW } from '../src/theme/tokens';

const read = (f: string) => readFileSync(new URL(f, import.meta.url), 'utf8');

test('a post with a video is known from any of the three places it can say so', () => {
  assert.equal(videoPost({ kind: 'motion' }), true);
  assert.equal(videoPost({ kind: 'photo', mediaKind: 'video', mediaUrl: '/media/a.mp4' }), true);
  assert.equal(videoPost({ kind: 'photo', media: [{ url: '/media/a.jpg', kind: 'image' }, { url: '/media/b.mp4', kind: 'video' }] }), true);
  assert.equal(videoPost({ kind: 'photo', media: [{ url: '/media/a.jpg', kind: 'image' }] }), false);
  assert.equal(videoPost({ kind: 'thought' }), false); assert.equal(videoPost(null), false);
});

test('a video opens the full-screen player at once from the feed, the shared watch hook and the grids, whatever the viewer switch says', () => {
  const social = read('../src/screens/Social.tsx'), hook = read('../src/screens/useWatch.tsx');
  assert.match(social, /if \(onWatch && postItems\(p, x => mediaUri\(x\)!\)\.some\(x => x\.kind === 'video'\)\) return onWatch\(p,/);      // no nvOn before it
  assert.match(social, /setWatch\(\{ id: p\.id, index, video: videoPost\(p\) \}\)/);
  assert.match(social, /\{watch && \(nvOn \|\| watch\.video\) \? <WatchFeed/);
  assert.match(hook, /if \(on \|\| videoPost\(p\)\) setAt\(\{ id: p\.id, index, video: videoPost\(p\) \}\); else navigation\.navigate\('PostDetail', \{ id: p\.id \}\);/);
  assert.match(hook, /view: at && \(on \|\| at\.video\) \? <WatchFeed/);
  for (const f of ['../src/screens/Hub.tsx', '../src/screens/Money.tsx']) assert.match(read(f), /const set = nvOn \|\| videoPost\(p\) \? gridSet\(/, f);
});

test('the story ground has the three theme looks and a small preview tile, and the hard purple is not among them', () => {
  assert.deepEqual(Object.keys(STORY_GROUND), ['light', 'dark', 'glass']);
  for (const k of Object.keys(STORY_GROUND) as (keyof typeof STORY_GROUND)[]) { assert.equal(STORY_GROUND[k].colors.length, 2); assert.ok(STORY_GROUND[k].ink); }
  assert.ok(STORY_GROUND.glass.blur > 0 && STORY_GROUND.light.blur === 0);
  assert.ok(STORY_PREVIEW.height <= 160);      // a tile, not a block
  assert.doesNotMatch(JSON.stringify(STORY_GROUND), /#6C3BFF/i);
  assert.doesNotMatch(readFileSync(new URL('../src/theme/tokens.ts', import.meta.url), 'utf8'), /export const mediaBox/);      // the media box lives in lib/mediaFit.ts (vibeloop8), not here twice
});
