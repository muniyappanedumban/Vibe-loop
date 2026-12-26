// Grids and rows ask for the smaller copy of a photo, not for the whole one (26 Dec: the Media page of a chat loaded 30 whole photos).
import { test } from 'node:test'; import assert from 'node:assert/strict'; import { readFileSync } from 'node:fs';
import { sizedUrl } from '../src/lib/sized.ts';
const src = (f: string) => readFileSync(new URL(`../src/${f}`, import.meta.url), 'utf8');
test('a tile gets a copy of its size, also for a private file with its signature', () => {
  const api = 'https://api.example';
  assert.equal(sizedUrl(`${api}/media/abc.jpg`, api, 96, 1), `${api}/media/abc.jpg?w=160`); assert.equal(sizedUrl(`${api}/media/abc.jpg?exp=1&sig=2`, api, 130, 2.6), `${api}/media/abc.jpg?exp=1&sig=2&w=720`);
  assert.equal(sizedUrl('file:///photo.jpg', api, 96, 3), 'file:///photo.jpg'); assert.equal(sizedUrl(`${api}/media/clip.mp4`, api, 96, 3), `${api}/media/clip.mp4`);
});
test('the small picture falls back to the whole one, and says so only when that fails too', () => {
  assert.match(src('components/SmallPic.tsx'), /if \(small !== uri && bad !== small\) setBad\(small\); else onError\?\.\(e\);/);
});
test('the grids and rows that loaded whole photos use it', () => {
  for (const f of ['chat/screens/ChatMedia.tsx', 'chat/TownMedia.tsx', 'chat/screens/Chats.tsx', 'screens/LoopPosts.tsx', 'shop/storeKit.tsx', 'shop/StorePage.tsx', 'screens/Reads.tsx', 'components/ProfileTabs.tsx', 'components/SocialExtras.tsx', 'screens/extras/B12.tsx', 'screens/Stays.tsx'])
    assert.match(src(f), /<SmallPic (key=\{u\} )?uri=/, f);
});
