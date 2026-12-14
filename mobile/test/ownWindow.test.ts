import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { opening, ours } from '../src/lib/ownWindow.ts';
import { smaller, wants } from '../src/lib/smallPhoto.ts';
const src = (f: string) => readFileSync(new URL(`../src/${f}`, import.meta.url), 'utf8');
test('only the first step back right after we opened a window is ours; leaving the app is covered', () => {
  assert.equal(ours(1000), false); opening(1000); assert.equal(ours(1200), true); assert.equal(ours(1300), false);
  opening(1000); assert.equal(ours(2501), false); assert.equal(ours(2502), false);
});
test('the cover asks that, and comes off when the app is in front', () => { assert.match(src('chat/PrivacyCover.tsx'), /st === 'active'\) \{ setHidden\(false\); keepOut\(\); \} else if \(!\(ours\(\) && safe\.current\)\) setHidden\(true\)/); });
const a = (o: object = {}) => ({ uri: 'file:///c/a%20b.jpeg', type: 'image', mimeType: 'image/jpeg', fileName: 'IMG 1.heic', fileSize: 9e7, width: 16320, height: 12240, ...o });
test('photos are made smaller one at a time, with the new size and name; videos and GIFs are left alone', async () => {
  let open = 0, most = 0; const seen: any[] = [], gone: string[] = [];
  const s = { shrink: async (path: string, side: number, q: number) => { seen.push([path, side, q]); most = Math.max(most, ++open); await new Promise(r => setTimeout(r, 1)); open--; return { path: '/c/vl 1.jpg', width: 4096, height: 3072, size: 2e6, mime: 'image/jpeg' }; } };
  const r = await smaller([a(), a({ type: 'video', mimeType: 'video/mp4' }), a({ mimeType: 'image/gif' }), a()], s, 0.9, 'x', u => gone.push(u));
  assert.deepEqual(seen, [['/c/a b.jpeg', 4096, 0.9], ['/c/a b.jpeg', 4096, 0.9]]); assert.equal(most, 1); assert.equal(gone.length, 2);
  assert.deepEqual([r[0].uri, r[0].width, r[0].fileSize, r[0].fileName, r[0].mimeType], ['file:///c/vl%201.jpg', 4096, 2e6, 'IMG 1.jpg', 'image/jpeg']); assert.equal(r[1].width, 16320); assert.equal(wants(a({ uri: 'content://x' })), false);
});
test('a photo that can’t be opened is said in words', async () => { await assert.rejects(smaller([a()], { shrink: async () => { throw new Error('OOM'); } }, 0.9, 'plain words'), /plain words/); });
test('the native part is found by the build and reads a smaller picture itself', () => {
  const c = JSON.parse(readFileSync(new URL('../modules/vl-photo/expo-module.config.json', import.meta.url), 'utf8')); const k = readFileSync(new URL('../modules/vl-photo/android/src/main/java/app/loopvib/photo/VlPhotoModule.kt', import.meta.url), 'utf8');
  assert.deepEqual(c.android.modules, ['app.loopvib.photo.VlPhotoModule']); assert.match(k, /setTargetSize/); assert.match(k, /Name\("VlPhoto"\)/); assert.match(src('lib/media.ts'), /requireOptionalNativeModule\('VlPhoto'\)/);
});
test('the camera in Make hands its photo back to the open Make (a tab inside Main)', () => { const c = src('screens/MakeCamera.tsx'); assert.match(c, /navigate\('Main', \{ screen: 'Create', params: \{ captured[^\n]*\{ pop: true \}\)/); assert.doesNotMatch(c, /navigate\('Create'/); });
