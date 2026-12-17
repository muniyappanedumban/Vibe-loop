import test from 'node:test'; import assert from 'node:assert/strict';
import * as E from '../src/lib/studioEdit.ts';
const f = (n: string, dur = 10): E.File => ({ url: `/media/${n}.mp4`, name: n, kind: 'video', dur });
const two = () => E.addFiles(E.blank('x'), [f('a'), f('b', 4)]);
const cap = (p: E.Project, at: number, until: number, text = 'hi') => E.addItem(p, 'captions', { at, until, text });

test('time: speed, joins and whole pictures, as on the server', () => {
  let p = two(); assert.equal(E.total(p.clips), 14);
  p = E.setClip(p, p.clips[0].id, { speed: 2, join: 'fade' }); assert.equal(E.len(p.clips[0]), 5); assert.equal(E.total(p.clips), 8.5); assert.deepEqual(E.starts(p.clips), [0, 4.5]);
  assert.deepEqual(E.at(p.clips, 1), { i: 0, src: 2 }); assert.equal(E.at(p.clips, 6).i, 1);
});
test('split, take out: the words stay on their pictures, what was on the part goes with it', () => {
  let p = cap(cap(two(), 1, 2), 12, 13, 'late'); const q = E.split(p, 5); assert.equal(q.clips.length, 3); assert.equal(E.total(q.clips), 14);
  assert.deepEqual(E.items(q, 'captions').map(i => i.at), [1, 12]); assert.ok(!('of' in q.clips[1]));
  const r = E.takeOut(q, q.clips[0].id); assert.deepEqual(E.items(r, 'captions').map(i => [i.at, i.text]), [[7, 'late']]);
  assert.equal(E.split(p, 0.05), p); p = E.addItem(p, 'music', { at: 0, until: 14, src: '/media/m.mp3' }); assert.equal(E.items(E.takeOut(p, p.clips[0].id), 'music')[0].until, 14);
});
test('reorder, copy, hold', () => {
  const p = cap(two(), 11, 12); const q = E.reorder(p, 1, 0); assert.equal(E.items(q, 'captions')[0].at, 1);
  assert.equal(E.copy(p, p.clips[1].id).clips.length, 3); const h = E.hold(p, 5); assert.deepEqual(h.clips.map(c => c.kind), ['video', 'still', 'video', 'video']); assert.equal(E.total(h.clips), 15.5); assert.equal(E.items(h, 'captions')[0].at, 12.5);
});
test('a word changed by hand loses the heard times; a locked track stays', () => {
  let p = E.addItem(two(), 'captions', { at: 0, until: 2, text: 'a b', words: [{ at: 0 }, { at: 1 }] }); const i = E.items(p, 'captions')[0];
  assert.equal(E.items(E.setItem(p, 'captions', i.id, { text: 'c' }), 'captions')[0].words, undefined); p = E.setTrack(p, 'captions', { locked: true }); assert.equal(E.dropItem(p, 'captions', i.id), p);
});
test('undo: one drag is one step; a new change clears redo', () => {
  let h = E.start(two()); const c = h.now.clips[0].id; for (const v of [1, 2, 3]) h = E.change(h, E.setClip(h.now, c, { zoom: 1 + v / 10 }), 'zoom'); assert.equal(h.past.length, 1);
  h = E.settle(h); h = E.change(h, E.takeOut(h.now, c)); h = E.undo(E.undo(h)); assert.equal(h.now.clips[0].zoom, 1); assert.equal(E.redo(h).now.clips[0].zoom, 1.3);
});
test('open: a Join clips project, and broken data', () => {
  const p = E.open({ title: 'old', speed: 2, keepOrig: false, clips: [{ url: '/media/a.mp4', name: 'a', dur: 10, start: 1, end: 5 }, { url: 'file:///x' }] });
  assert.equal(p.clips.length, 1); assert.equal(p.clips[0].speed, 2); assert.equal(p.clips[0].sound, 0); assert.equal(p.files.length, 1); assert.deepEqual(E.open(null).clips, []);
  const b = E.open(JSON.parse(JSON.stringify(two()))); assert.equal(E.total(b.clips), 14); assert.equal(E.missing(E.blank()), 'clips');
});

test('subtitle files go out and come back the same, and only words are taken', () => {
  let p = E.addFiles(E.blank(), [{ url: '/media/a.mp4', name: 'a', kind: 'video', dur: 60 }]); p = E.addItem(p, 'captions', { at: 1.5, until: 3, text: 'வணக்கம் friends', alt: 'Hello' }); p = E.addItem(p, 'captions', { at: 4, until: 5.25, text: 'The end' });
  for (const k of ['srt', 'vtt'] as const) assert.deepEqual(E.fromSubs(E.toSubs(p, k), 60), [{ at: 1.5, until: 3, text: 'வணக்கம் friends Hello' }, { at: 4, until: 5.25, text: 'The end' }]);
  assert.deepEqual(E.fromSubs('WEBVTT\r\n\r\nSTYLE\r\n::cue{}\r\n\r\n00:01.000 --> 00:02.000 line:0\r\n<v Asha><b>Hi</b> {\\an8}you\r\n\r\n00:59.000 --> 01:40.000\r\nlate\r\n\r\n02:00.000 --> 02:01.000\r\ngone', 60), [{ at: 1, until: 2, text: 'Hi you' }, { at: 59, until: 60, text: 'late' }]);
  assert.deepEqual(E.fromSubs('not a subtitle', 60), []);
  const words = (t: string) => E.fromSubs(`00:01.000 --> 00:02.000\n${t}`, 60)[0]?.text;
  assert.equal(words('a<scr<b>ipt>b'), 'ab'); assert.equal(words('5 &lt; 6 &amp;lt; 7'), '5 < 6 &lt; 7'); assert.equal(words('<'.repeat(200000) + 'x')?.length, 300);
});

test('moving captions, following and the cover are kept, and what is broken is left out', () => {
  let p = E.addItem(two(), 'captions', { at: 1, until: 3, text: 'one two three four' }); const c = p.clips[0].id; const i = E.items(p, 'captions')[0], a = (m: E.Move, t: number) => E.arriving(m, i, t);
  assert.deepEqual([a('type', 1).to, a('type', 1.4).to, a('type', 2.9).to], [1, 2, 4]); assert.deepEqual([a('word', 1.6).from, a('word', 1.6).to], [1, 2]); assert.equal(a('pop', 1).big, 0.7); assert.deepEqual(a('pop', 2), a('none', 2)); assert.equal(a('rise', 1.05).low > 0, true);
  p = E.setClip(p, c, { follow: { at: 2, x: 0.2, y: 0.4, ar: 0.5625, all: false } }); p = { ...p, progress: { colour: '#FFD500', place: 'top' }, cover: { at: 3 } }; const b = E.open(JSON.parse(JSON.stringify(p))); assert.deepEqual([b.clips[0].follow!.x, b.progress!.place, b.cover!.at], [0.2, 'top', 3]);
  assert.equal(E.setClip(p, c, { flip: true }).clips[0].follow!.x, 0.8); assert.equal(E.setClip(p, c, { turn: 90 }).clips[0].follow, null);
  const bad = E.open({ ...JSON.parse(JSON.stringify(p)), progress: { colour: 'red' }, cover: { url: 'file:///x' } }); assert.deepEqual([bad.progress, bad.cover], [undefined, undefined]);
});
