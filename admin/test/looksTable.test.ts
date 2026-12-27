import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { GROUP_WORDS, groupNotes, swatchStyle } from '../src/looksTable';

test('a swatch takes the look line as its filter and the first wash as its cover', () => {
  const plain = swatchStyle('none', ''); assert.equal(plain.base.filter, undefined); assert.equal(plain.over, null);
  const s = swatchStyle('brightness(1.04) contrast(1.05)', '#fff1e8@1@multiply');
  assert.equal(s.base.filter, 'brightness(1.04) contrast(1.05)'); assert.equal(s.over?.background, '#fff1e8'); assert.equal(s.over?.mixBlendMode, 'multiply'); assert.equal(s.over?.opacity, 1);
  assert.equal(swatchStyle('sepia(0.3)', 'red@1@screen').over, null);                      // only a hex colour is drawn
  assert.equal(swatchStyle('sepia(0.3)', '#112233@0@screen').over, null);                  // nothing to lay over
});
test('every group in the list has words, and the notes count the looks', () => {
  const d = JSON.parse(readFileSync(new URL('../../backend/app/data/new_looks.json', import.meta.url), 'utf8'));
  const cats = (d.cats as string[]).filter(c => !d.gone.includes(c)).concat(Array.from(new Set((d.arts as string[][]).map(a => a[2]))));
  assert.deepEqual(cats.filter(c => !GROUP_WORDS[c]), []);
  const n = groupNotes([{ cat: 'Studio', on: true }, { cat: 'Studio', on: false }, { cat: 'Mono', on: true }], [{ name: 'Studio', on: true }, { name: 'Mono', on: false }]);
  assert.deepEqual(n.map(x => [x.name, x.count, x.onCount, x.on]), [['Studio', 2, 1, true], ['Mono', 1, 1, false]]);
  assert.equal(groupNotes([], [{ name: 'Nowhere', on: true }])[0].words, '');
});
