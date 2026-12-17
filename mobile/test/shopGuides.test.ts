// The shop's guides: every written film has its drawings, and the player's small rules.
import test from 'node:test';
import assert from 'node:assert/strict';
import { createHash } from 'node:crypto';
import { readFileSync } from 'node:fs';
import { CROSS, FILMS, MARK, P, layerOf, sceneOf } from '../src/shop/guideArt';
import { after, guidesAsked, mayOpen, mixed, mustLeft, opened, sceneMs, voiceOf, type Guide } from '../src/shop/guideRules';

const written = JSON.parse(readFileSync(new URL('../../backend/app/data/shop_guides.json', import.meta.url), 'utf8')).guides as { id: string; scenes: { kind: string }[] }[];
test('every written guide has one drawing for each scene, made of things that exist', () => {
  for (const g of written) assert.equal(FILMS[g.id.replaceAll('.', '-')]?.length, g.scenes.length, g.id);
  for (const s of [...Object.values(FILMS).flat(2), MARK, CROSS]) { const l = layerOf(s); assert.ok(P[l.name], s); assert.ok([l.x, l.y, l.size].every(Number.isFinite) && ['pop', 'drop', 'slide', 'rise', 'ring', 'bob', 'ride', 'shake'].includes(l.move), s); }
});
test('a rule gets its tick or its cross last; a film without drawings is never empty', () => {
  assert.equal(sceneOf('store-start', 1, 'do').layers.at(-1)!.name, 'right'); assert.equal(sceneOf('store-start', 2, 'not').layers.at(-1)!.name, 'wrong');
  assert.ok(sceneOf('made-by-admin', 7, 'say').layers.length >= 2);
});
const g = (id: string, x: Partial<Guide> = {}): Guide => ({ id, lang: 'en', title: id, ask: 'q', answers: ['a', 'b'], scenes: [{ kind: 'say', words: 'x' }, { kind: 'do', words: 'y'.repeat(160) }], scene: id, seconds: 10, must: false, before: '', seen: false, ...x });
test('a scene stays long enough to be read', () => { assert.equal(sceneMs(g('a'), 0), 5000); assert.equal(sceneMs(g('a'), 1), 9200); });
test('answers are mixed, always the same way for one guide, and not the right one first everywhere', () => {
  for (const x of written) assert.deepEqual([...mixed(x.id, 3)].sort(), [0, 1, 2]); assert.deepEqual(mixed('a', 4), mixed('a', 4));
  const first = written.filter(x => mixed(x.id, 2)[0] === 0).length; assert.ok(first > 5 && first < 24, String(first));
});
test('what must be seen comes first', () => { const l = [g('a', { seen: true }), g('b'), g('c', { must: true })]; assert.deepEqual(mustLeft(l).map(x => x.id), ['c']); assert.equal(after(l, 'a')?.id, 'c'); assert.equal(after([g('a'), g('b')], 'a')?.id, 'b'); assert.equal(after([g('a')], 'a'), null); });
test('the opening picture counts by day', () => { assert.ok(mayOpen(null, 'd1', 1)); const k = opened(null, 'd1'); assert.equal(k, 'd1|1'); assert.ok(!mayOpen(k, 'd1', 1)); assert.ok(mayOpen(k, 'd1', 2)); assert.ok(mayOpen(k, 'd2', 1)); assert.equal(opened(k, 'd1'), 'd1|2'); assert.equal(opened(k, 'd2'), 'd2|1'); });
test('small ones', () => { assert.equal(voiceOf('ta'), 'ta-IN'); assert.equal(voiceOf('en-IN'), 'en-IN'); assert.ok(guidesAsked({ status: 409, body: { detail: { code: 'guides' } } })); assert.ok(!guidesAsked({ status: 409, body: { detail: 'no' } })); });
test('the drawings for the server film were made again after a change (scripts/guide-art.mjs)', () => {
  const made = JSON.parse(readFileSync(new URL('../../backend/app/assets/guides/films.json', import.meta.url), 'utf8')).made;
  assert.equal(made, createHash('sha256').update(JSON.stringify([P, FILMS])).digest('hex').slice(0, 16));
});
