import { test, beforeEach } from 'node:test'; import assert from 'node:assert/strict';
import { _forget, freshVideo, withVideo } from '../src/lib/freshVideo';
beforeEach(_forget);
const P = { id: 'p', mediaUrl: '/media/old.mp4', text: 'mine' };
test('the feed gets the finished video; the rest of the post stays', async () => {
  let list: any[] = [P, { id: 'q', mediaUrl: '/media/q.mp4' }], n = 0;
  const go = () => freshVideo(P as any, async () => { n++; return { id: 'p', mediaUrl: '/media/new.mp4', edit: { rendered: true }, text: 'x' } as any; }, f => { list = f(list); });
  assert.equal(await go(), true); assert.deepEqual([list[0].mediaUrl, list[0].text, list[0].edit.rendered, list[1].mediaUrl], ['/media/new.mp4', 'mine', true, '/media/q.mp4']);
  assert.equal(await go(), false); assert.equal(n, 1);      // once per address: a broken file is not asked for again and again
});
test('same address, another post or no answer: nothing changes', async () => {
  assert.equal(withVideo(P, { id: 'p', mediaUrl: '/media/old.mp4' }), null); assert.equal(withVideo(P, { id: 'z', mediaUrl: '/media/n.mp4' }), null);
  let put = 0; assert.equal(await freshVideo(P, async () => { throw new Error('offline'); }, () => { put++; }), false); assert.equal(put, 0);
});
