import { test } from 'node:test';
import assert from 'node:assert/strict';
import { BACKDROPS, nextBackdrop, backdropName, backdropUrl } from '../src/chat/callBackdrops';

test('tapping goes through every backdrop once and ends at none', () => {
  let m = 'none'; const seen: string[] = [];
  for (let i = 0; i < BACKDROPS.length; i++) { m = nextBackdrop(m); seen.push(m); }
  assert.deepEqual(seen, BACKDROPS.map(b => b.id)); assert.equal(nextBackdrop(m), 'none'); assert.equal(nextBackdrop('blur'), BACKDROPS[0].id);
});
test('ids are unique, colours are plain hex, names are short', () => {
  assert.equal(new Set(BACKDROPS.map(b => b.id)).size, BACKDROPS.length);
  for (const b of BACKDROPS) { assert.match(b.from, /^#[0-9A-F]{6}$/i); assert.match(b.to, /^#[0-9A-F]{6}$/i); assert.ok(b.name.length <= 8); }
  assert.equal(backdropName('sea'), 'Sea'); assert.equal(backdropName('none'), null);
});
test('with no canvas (phone app) there is no picture, and an unknown id gives none', () => { assert.equal(backdropUrl('sea'), null); assert.equal(backdropUrl('nope'), null); });
