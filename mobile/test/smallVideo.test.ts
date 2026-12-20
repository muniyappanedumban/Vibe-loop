import { test } from 'node:test';
import assert from 'node:assert/strict';
import { smallerVideos, wantsVideo, MIN_BYTES } from '../src/lib/smallVideo';
const big = { uri: 'file:///x/a%20b.mov', type: 'video', fileSize: MIN_BYTES * 3, fileName: 'a b.mov', width: 3840, height: 2160 };
test('only big local videos are shrunk', () => {
  assert.equal(wantsVideo(big), true);
  assert.equal(wantsVideo({ ...big, fileSize: 1000, width: 1280, height: 720 }), false);
  assert.equal(wantsVideo({ ...big, type: 'image' }), false);
  assert.equal(wantsVideo({ ...big, uri: 'content://x' }), false);
});
test('a smaller result replaces the video; failure or no saving keeps it', async () => {
  const seen: string[] = []; const dropped: string[] = [];
  const ok = { shrink: async (p: string) => { seen.push(p); return { path: '/c/o.mp4', width: 1280, height: 720, size: 1000 }; } };
  const [r] = await smallerVideos([big], ok, u => dropped.push(u));
  assert.equal(seen[0], '/x/a b.mov'); assert.equal(r.uri, 'file:///c/o.mp4'); assert.equal(r.fileName, 'a b.mp4'); assert.equal(r.fileSize, 1000);
  const bad = { shrink: async () => { throw new Error('x'); } };
  assert.deepEqual(await smallerVideos([big], bad), [big]);
  const worse = { shrink: async () => ({ path: '/c/w.mp4', width: 1, height: 1, size: big.fileSize + 1 }) };
  assert.deepEqual(await smallerVideos([big], worse, u => dropped.push(u)), [big]); assert.deepEqual(dropped, ['file:///c/w.mp4']);
});
