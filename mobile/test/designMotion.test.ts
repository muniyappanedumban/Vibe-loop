// R110: one key per motion; each design only changes how it is drawn. Today's look keeps today's motion exactly.
import { test } from 'node:test'; import assert from 'node:assert/strict'; import { readFileSync } from 'node:fs';
import { motionStyle } from '../src/theme/designMotion';
import { DESIGN_NAMES } from '../src/theme/designs';
test('no design = today\'s motion values', () => { assert.deepEqual(motionStyle(null), { ms: null, bounce: 12, speed: 16, rise: 16, slide: 24, popFrom: 0.6, depth: false }); });
test('every design has its own style, and they differ', () => {
  const xs = DESIGN_NAMES.map(d => JSON.stringify(motionStyle(d)));
  assert.equal(new Set(xs).size, DESIGN_NAMES.length); assert.equal(motionStyle('stage').depth, true); assert.equal(motionStyle('tiles').bounce, 0); assert.equal(motionStyle('aura').rise, 12);
});
test('Fx reads the design; the switch and Reduce Motion still decide whether it runs', () => {
  const s = readFileSync(new URL('../src/lib/motion.tsx', import.meta.url), 'utf8');
  assert.match(s, /const ms = motionStyle\(design\(\)\)/); assert.match(s, /if \(!on \|\| !run_\) \{ v\.setValue\(1\); return; \}/);
});
