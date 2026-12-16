import { test } from 'node:test';
import assert from 'node:assert/strict';
import { firstPicks, jobBody, moodSets, photoBodies, problem, type StudioJob, type Tools } from '../src/lib/studioTools.ts';
const T: Tools = { ready: true, tools: {}, bitrates: [128, 192], maxSec: 7200, watermark: 'brand', withoutWatermark: true }, q = { formats: ['mp4'], qualities: [{ id: '1080p', why: null }] }, src = { url: '/media/a.mp4', name: 'a', dur: 75 };
test('colour asks for a change first and sends only what was chosen', () => {
  const p = firstPicks(q, T, 75); assert.equal(problem('colour', src, p, 7200), 'plain'); const c = { ...p, temp: 20 }; assert.equal(problem('colour', src, c, 7200), null); assert.deepEqual(jobBody('colour', src, c), { type: 'colour', src: src.url, format: 'mp4', temp: 20, tint: 0, quality: '1080p' });
  assert.deepEqual((jobBody('colour', src, { ...c, look: 'l1', strength: 60 }) as any).look, 'l1');
});
test('a moving picture is at most 15 seconds; a smaller video has a quality; split for Moods sends the seconds', () => {
  const g = firstPicks({ formats: ['gif'], maxSec: 15 }, T, 75); assert.equal(g.end, 15); assert.equal(problem('gif', src, g, 7200), null); assert.equal(problem('gif', src, { ...g, end: 20 }, 7200), 'gif'); assert.ok(!('bitrate' in jobBody('gif', src, g)));
  const s = { ...firstPicks(q, T, 75), cut: 'split' as const, parts: 3, every: 30 }; assert.equal(problem('cut_video', src, s, 7200), null); assert.equal((jobBody('cut_video', src, s) as any).every, 30); assert.ok(!('parts' in jobBody('cut_video', src, s))); assert.equal(problem('cut_video', src, { ...s, every: 90 }, 7200), 'every');
});
test('photos: one request each, or one for the PDF; Moods only when every part is ready, in order', () => {
  const p = { ...firstPicks({ formats: ['jpg'] }, T, 0), size: 'small' as const }, l = [{ url: '/media/a.jpg', name: 'a' }, { url: '/media/b.jpg', name: 'b' }]; assert.equal(photoBodies('photo_change', l, p).length, 2); assert.deepEqual(photoBodies('photos_pdf', l, p), [{ type: 'photos_pdf', srcs: ['/media/a.jpg', '/media/b.jpg'] }]);
  const j = (part: number, o: Partial<StudioJob> = {}): StudioJob => ({ id: `j${part}`, type: 'cut_video', status: 'done', set: 's1', part, parts: 3, out: `/media/${part}.mp4`, ...o });
  assert.deepEqual(moodSets([j(3), j(1), j(2)])[0].map(x => x.part), [1, 2, 3]); assert.equal(moodSets([j(1), j(2)]).length, 0); assert.equal(moodSets([j(1), j(2), j(3, { status: 'queued' })]).length, 0);
});
