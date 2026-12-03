import test from 'node:test';
import assert from 'node:assert/strict';
import { cleanLayout, firstLoops, homeLook } from '../src/lib/homeLayout.ts';

test('off, or nothing chosen: the home page stays as the design draws it', () => {
  for (const f of [{}, undefined, { homeLayout: 'yes' }]) for (const m of ['feed', 'grid', 'loops'] as const) for (const d of [true, false]) assert.deepEqual(homeLook(f, m, d), { grid: d, loops: false });
  assert.deepEqual(homeLook({ homeLayout: true }, 'auto', true), { grid: true, loops: false }); assert.equal(cleanLayout('x'), 'auto'); assert.equal(cleanLayout('grid'), 'grid');
});
test('the choice wins over the design', () => {
  const on = { homeLayout: true };
  assert.deepEqual([homeLook(on, 'feed', true), homeLook(on, 'grid', false), homeLook(on, 'loops', true), homeLook(on, 'loops', false)], [{ grid: false, loops: false }, { grid: true, loops: false }, { grid: true, loops: true }, { grid: false, loops: true }]);
});
test('Loops first: open tests, then released; never archived or drafts; ten at most', () => {
  assert.deepEqual(firstLoops(['released', 'archived', 'testing', 'draft', 'locked'].map(status => ({ status }))).map(l => l.status), ['testing', 'released']); assert.equal(firstLoops(Array(20).fill({ status: 'testing' })).length, 10);
});
