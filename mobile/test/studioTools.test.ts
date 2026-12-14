import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { clock, firstPicks, firstQuality, jobBody, nextAsk, problem, seconds, soundBody, waits, type Tools } from '../src/lib/studioTools.ts';

const all = { formats: ['mp4', 'mov'], qualities: [{ id: '480p', why: null }, { id: '720p', why: null }, { id: '1080p', why: 'part of a plan' }] };
const t: Tools = { ready: true, tools: { export: all }, bitrates: [128, 192, 320], maxSec: 7200, watermark: 'brand', withoutWatermark: false };
const src = { url: '/media/a.mp4', name: 'a', dur: 100 }; const p = firstPicks(all, t, 100);

test('times go there and back', () => {
  for (const [n, s] of [[0, '0:00'], [65.5, '1:05.5'], [3725, '1:02:05'], [7200, '2:00:00'], [59.96, '1:00']] as const) assert.equal(clock(n), s);
  for (const s of ['0:00', '1:05.5', '1:02:05', '2:00:00']) assert.equal(clock(seconds(s)!), s);
  assert.equal(seconds('125'), 125);
  for (const bad of ['', 'abc', '1:75', '1:2:3:4', '-5', '1:', '1.5:10', '1e3']) assert.equal(seconds(bad), null, bad);
});
test('never starts with a quality that needs a plan', () => { assert.equal(firstQuality(all), '720p'); assert.equal(firstQuality({ formats: [], qualities: [{ id: '4k', why: 'plan' }] }), ''); assert.equal(firstQuality({ formats: [], qualities: [{ id: '1080p', why: null }, { id: '4k', why: null }] }), '1080p'); });
test('what the server would refuse is said before it is sent', () => {
  assert.equal(problem('export', null, p, 7200), 'file'); assert.equal(problem('export', { ...src, dur: 7300 }, p, 7200), 'long'); assert.equal(problem('export', src, { ...p, quality: '' }, 7200), 'quality');
  assert.equal(problem('cut_video', src, { ...p, start: 30, end: 10 }, 7200), 'time'); assert.equal(problem('cut_video', src, { ...p, start: 30, end: 130 }, 7200), 'time');
  assert.equal(problem('cut_video', src, { ...p, cut: 'remove' }, 7200), 'all'); assert.equal(problem('cut_video', src, { ...p, start: 5, cut: 'remove' }, 7200), null); assert.equal(problem('export', src, p, 7200), null);
});
test('each tool sends only what is its own', () => {
  assert.deepEqual(jobBody('export', src, p), { type: 'export', src: '/media/a.mp4', format: 'mp4', quality: '720p' });
  assert.deepEqual(jobBody('export', src, { ...p, fps: 60, plain: true }), { type: 'export', src: '/media/a.mp4', format: 'mp4', quality: '720p', fps: 60, watermark: 'none' });
  assert.deepEqual(jobBody('cut_video', src, { ...p, start: 5, end: 9, cut: 'remove' }), { type: 'cut_video', src: '/media/a.mp4', format: 'mp4', start: 5, end: 9, cut: 'remove' });
  assert.deepEqual(jobBody('convert_audio', src, { ...p, format: 'aac', plain: true }), { type: 'convert_audio', src: '/media/a.mp4', format: 'aac', bitrate: 192 });
  assert.deepEqual(jobBody('cut_audio', src, { ...p, format: 'wav', start: 1, end: 2 }), { type: 'cut_audio', src: '/media/a.mp4', format: 'wav', start: 1, end: 2, cut: 'keep' });
});
test('only what is marked for ads says so, with its name', () => {
  assert.deepEqual(jobBody('export', { ...src, name: 'x'.repeat(200) }, { ...p, ads: true }), { type: 'export', src: '/media/a.mp4', format: 'mp4', quality: '720p', forAds: true, title: 'x'.repeat(120) });
});
test('split, cut silence and photos', () => {
  const s = { ...p, start: 5, end: 9, parts: 3 };
  assert.deepEqual(jobBody('cut_video', src, { ...s, cut: 'split' }), { type: 'cut_video', src: '/media/a.mp4', format: 'mp4', cut: 'split', parts: 3 });
  assert.deepEqual(jobBody('cut_video', src, { ...s, cut: 'silence' }), { type: 'cut_video', src: '/media/a.mp4', format: 'mp4', cut: 'silence' });
  assert.deepEqual(jobBody('photos', src, { ...s, format: 'jpg' }), { type: 'photos', src: '/media/a.mp4', format: 'jpg', start: 5, parts: 3, end: 9 });
  assert.deepEqual(jobBody('photos', src, { ...s, format: 'png', parts: 1 }), { type: 'photos', src: '/media/a.mp4', format: 'png', start: 5, parts: 1 });
  assert.equal(problem('cut_video', { ...src, dur: 2 }, { ...s, cut: 'split' }, 7200), 'short'); assert.equal(problem('cut_video', { ...src, dur: 0 }, { ...s, cut: 'split' }, 7200), 'length');
  assert.equal(problem('cut_video', { ...src, dur: 10.04 }, { ...s, start: 0, end: 10, cut: 'remove' }, 7200), 'all'); assert.equal(problem('cut_video', src, { ...s, start: 9, end: 1, cut: 'silence' }, 7200), null);
  assert.equal(problem('photos', src, { ...s, start: 100, parts: 1 }, 7200), 'time'); assert.equal(problem('photos', src, { ...s, end: 4 }, 7200), 'time'); assert.equal(problem('photos', src, { ...s, end: 4, parts: 1 }, 7200), null);
});
test('the sound is saved beside the video only when that tool is open', () => {
  assert.equal(soundBody(src, t), null);
  assert.deepEqual(soundBody(src, { ...t, tools: { ...t.tools, convert_audio: { formats: ['aac'] } } }), { type: 'convert_audio', src: '/media/a.mp4', format: 'aac', bitrate: 192 });
});
test('asks often at first, then rarely, and only while something is open', () => { assert.equal(nextAsk(0), 4); assert.equal(nextAsk(500), 60); assert.ok(waits({ id: '1', type: 'x', status: 'queued' }) && !waits({ id: '1', type: 'x', status: 'failed' })); });
test('strictly OFF, and the Studio page leaves it out then', () => {
  assert.match(readFileSync('src/screens/StudioTools.tsx', 'utf8'), /features as any\)\.studioJobs === true\);\n  const me = .*\n  return on \? <Open key=\{me/);
  assert.match(readFileSync('src/screens/StudioHub.tsx', 'utf8'), /route: tools \? 'StudioTools' : undefined/);
});
test('Studio opens the media library and face tints, each only while it is on', () => {
  const s = readFileSync('src/screens/StudioHub.tsx', 'utf8');
  assert.match(s, /route: library \? 'MediaLibrary' : undefined/); assert.match(s, /route: tints \? 'FaceTints' : undefined/);
  assert.match(s, /sectionOn\('MediaLibrary'/); assert.match(s, /offered\(c\.cfg\.features\)\.length > 0/);
});
