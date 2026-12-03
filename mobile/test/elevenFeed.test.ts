import { test } from 'node:test'; import assert from 'node:assert/strict'; import fs from 'node:fs'; import path from 'node:path';
import { blocksOf, inkOn, needsCard, PATTERN } from '../src/lib/elevenFeed';
import { ELEVEN, ELEVEN_NAMES } from '../src/theme/eleven';
const ids = (n: number) => Array.from({ length: n }, (_, i) => ({ id: `p${i}`, kind: 'photo' }) as any);
const none = () => false;

test('every design shows every Drop once, in order, with one promo and one ad', () => {
  for (const d of ELEVEN_NAMES) for (const n of [0, 1, 2, 3, 4, 9, 23]) {
    const b = blocksOf(d, ids(n), null, none);
    assert.deepEqual(b.flatMap(x => x.posts.map(p => p.id)), ids(n).map(p => p.id), d);
    assert.equal(b.filter(x => x.promo).length, n ? 1 : 0); assert.equal(b.filter(x => x.ad).length, n > 2 ? 1 : 0);
  }
});
test('the caught-up line stands right before the first Drop already seen, even inside a group', () => {
  for (const d of ELEVEN_NAMES) { const b = blocksOf(d, ids(12), 'p4', none); const at = b.filter(x => x.catchUp); assert.equal(at.length, 1, d); assert.equal(at[0].posts[0].id, 'p4', d); }
});
test('a blocked person is never drawn and leaves no hole; the caught-up line moves to the next Drop', () => {
  const b = blocksOf('sticker', ids(6), 'p2', p => p.id === 'p2');
  assert.deepEqual(b.flatMap(x => x.posts.map(p => p.id)), ['p0', 'p1', 'p3', 'p4', 'p5']); assert.equal(b.find(x => x.catchUp)!.posts[0].id, 'p3');
});
test('a Drop with something to press inside keeps the full card, alone', () => {
  for (const p of [{ poll: {} }, { boosted: true }, { kind: 'question' }, { kind: 'audio' }, { edit: { duetOf: 'x' } }, { canvas: { products: [1] } }, { canvas: { stickers: [1] } }, { canvas: { dual: true } }]) assert.equal(needsCard({ id: 'a', ...p } as any), true);
  const l = ids(5); l[2].poll = {}; const b = blocksOf('raga', l, null, none); const c = b.find(x => x.card)!; assert.deepEqual(c.posts.map(p => p.id), ['p2']); assert.deepEqual(b.flatMap(x => x.posts.map(p => p.id)), ['p0', 'p1', 'p3', 'p4', 'p2']);   // after the shelf it was met in
});
test('the eleven are laid out differently, not only coloured differently', () => {
  const src = fs.readFileSync(path.join(import.meta.dirname, '../src/components/ElevenFeed.tsx'), 'utf8'); const bar = fs.readFileSync(path.join(import.meta.dirname, '../src/navigation/ElevenBar.tsx'), 'utf8');
  const drawn = src.match(/const DRAW[^=]*= \{([^}]*)\}/)![1].split(',').map(x => x.split(':')[1].trim()); assert.equal(new Set(drawn).size, 11);
  for (const d of ELEVEN_NAMES.filter(x => x !== 'atrium')) assert.ok(bar.includes(`kind === '${d}'`), d);
  const shape = (d: typeof ELEVEN_NAMES[number]) => JSON.stringify([ELEVEN[d].bubble(true, false), ELEVEN[d].profile(false).cover, ELEVEN[d].header.align, ELEVEN[d].chatRow(false).avatar, ELEVEN[d].motion]);
  assert.equal(new Set(ELEVEN_NAMES.map(shape)).size, 11); assert.ok(PATTERN.raga.length > 1);
});
test('words on a coloured block are black or white, whichever reads better', () => { assert.equal(inkOn('#0A0F35'), '#FFFFFF'); assert.equal(inkOn('#FFD84D'), '#0B1020'); });
