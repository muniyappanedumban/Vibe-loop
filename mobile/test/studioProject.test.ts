import test from 'node:test';
import assert from 'node:assert/strict';
import { toBody, fromBody, same, type Edit } from '../src/lib/studioProject';

const e: Edit = { speed: 1.5, keepOrig: false, voice: '/media/v1.m4a', music: { id: 's1', title: 'Song' },
  clips: [{ uri: 'file:///a.mp4', url: '/media/a.mp4', mime: 'video/mp4', name: 'a.mp4', dur: 9, start: '1.5', end: '4' }, { uri: 'file:///b.mp4', url: '/media/b.mp4', mime: 'video/mp4', name: 'b.mp4', dur: 0, start: '', end: '' }] };
test('a saved project opens the same on another phone, and counts as saved', () => {
  const b = toBody(' Trip ', e); assert.equal(b.title, 'Trip'); assert.ok(!JSON.stringify(b).includes('file:'));
  const o = fromBody(JSON.parse(JSON.stringify(b))); assert.ok(same(toBody('Trip', o), b));
  assert.deepEqual([o.clips[0].start, o.clips[0].end, o.clips[1].end, o.voice, o.speed, o.keepOrig], ['1.5', '4', '', '/media/v1.m4a', 1.5, false]);
  assert.ok(!same(toBody('Trip 2', o), b)); assert.ok(!same(b, null));
});
test('a damaged project opens with what can be read', () => {
  for (const b of [null, undefined, {}, { clips: 'x' }, { clips: [null, 5, { url: 'https://elsewhere/x.mp4' }, { url: '/media/../x' }] }]) assert.deepEqual(fromBody(b as any), { clips: [], speed: 1, keepOrig: true, voice: null, music: null });
  assert.equal(fromBody({ speed: 99, clips: Array(30).fill({ url: '/media/a.mp4' }) }).clips.length, 10);
});
