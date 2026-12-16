import test from 'node:test'; import assert from 'node:assert/strict';
import * as E from '../src/lib/studioEdit.ts'; import { apply, choose, cutOut, film, type Step } from '../src/lib/studioPlan.ts';
const U = '/media/a.mp4'; const p = () => E.addFiles(E.blank(), [{ url: U, name: 'a', kind: 'video', dur: 20 }]);
const step = (edits: any[]): Step => ({ id: '1', kind: 'x', says: 'Keep take 2 of “hi”', why: '', on: true, saves: 0, edits });
test('a stretch of a file goes out, whatever the speed, and words stay on what was said', () => {
  const q = cutOut(E.setClip(p(), p().clips[0].id, {}), U, 5, 10); assert.deepEqual(q.clips.map(c => [c.start, c.end]), [[0, 5], [10, 20]]); assert.equal(film(q, U, 12), 7); assert.equal(film(q, U, 7), null);
  const r = apply(p(), [step([{ op: 'cut', url: U, from: 5, to: 10 }]), step([{ op: 'captions', url: U, items: [{ from: 1, until: 2, text: 'one', words: [{ at: 1 }] }, { from: 6, until: 7, text: 'gone' }, { from: 12, until: 13, text: 'two', words: [{ at: 12 }] }] }])]);
  assert.deepEqual(E.items(r, 'captions').map(i => [i.text, i.at, i.words[0].at]), [['one', 1, 1], ['two', 7, 7]]);
});
test('never an empty film; end at so many seconds; music ends with the film', () => {
  assert.equal(cutOut(p(), U, 0, 20).clips.length, 1); const m = E.addItem(p(), 'music', { at: 0, until: 20, src: '/media/m.mp3', gain: -12 });
  const r = apply(m, [step([{ op: 'short', seconds: 12 }, { op: 'music', by: -6 }])]); assert.equal(E.total(r.clips), 12); assert.deepEqual([E.items(r, 'music')[0].until, E.items(r, 'music')[0].gain], [12, -18]);
});
test('closer on a line, an extra clip over it, a style, something unknown', () => {
  const r = apply(p(), [step([{ op: 'zoom', url: U, from: 4, to: 8 }, { op: 'extra', url: U, from: 4, to: 6, src: '/media/b.mp4', name: 'b' }, { op: 'style', style: { captions: { ...E.CAPS, size: 'big' } } }, { op: 'new' }])]);
  assert.deepEqual(r.clips.map(c => c.zoomTo), [null, 1.2, null]); assert.equal(E.items(r, 'broll')[0].at, 4); assert.equal(r.captions.size, 'big'); assert.equal(E.total(r.clips), 20);
});
test('another take', () => {
  const s = step([{ op: 'cut', url: U, from: 0, to: 2 }, { op: 'note', url: U, takes: [{ n: 1, from: 0, to: 2, keep: false }, { n: 2, from: 3, to: 6, keep: true }] }]); const c = choose(s, 1);
  assert.equal(c.says, 'Keep take 1 of “hi”'); assert.equal(c.saves, 3); assert.deepEqual(c.edits[0], { op: 'cut', url: U, from: 3, to: 6 });
});
