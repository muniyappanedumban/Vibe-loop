import { test } from 'node:test';
import assert from 'node:assert/strict';
import * as E from '../src/lib/studioEdit';
import { unsafeParts } from '../src/lib/studioSafe';

const base = (shape: E.Shape): E.Project => ({ v: 2, title: '', shape, fit: 'fill', files: [], clips: [], even: true, captions: { ...E.CAPS },
  tracks: [{ id: 'c', kind: 'captions', items: [{ id: 'w1', at: 0, until: 2, text: 'hi' }] }, { id: 'o', kind: 'overlay', items: [{ id: 'o1', at: 1, until: 3, layer: { kind: 'title', value: 'Sale', y: 0.92 } }] }] } as any);

test('tall film: captions at the bottom and low text are flagged and moved out', () => {
  const p = base('9:16'); const xs = unsafeParts(p); assert.deepEqual(xs.map(x => x.key), ['captions', 'o1']);
  const q = xs.reduce((z, x) => x.fix(z), p); assert.equal(q.captions.place, 'middle'); assert.ok((E.items(q, 'overlay')[0].layer.y as number) <= 0.8); assert.equal(unsafeParts(q).length, 0);
});
test('wide film has no buttons over it', () => { assert.equal(unsafeParts(base('16:9')).length, 0); });
