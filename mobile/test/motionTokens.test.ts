import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync, readdirSync, statSync } from 'node:fs';
const walk = (d: string): string[] => readdirSync(d).flatMap(f => { const p = `${d}/${f}`; return statSync(p).isDirectory() ? walk(p) : /\.tsx?$/.test(f) ? [p] : []; });
// Owner 1 Dec: one place for motion timing, and every animation honours Reduce Motion.
test('no animation in the app hard-codes a duration: timings come from theme/motionTokens', () => {
  for (const f of walk('src')) {
    if (f.endsWith('theme/motionTokens.ts')) continue;
    assert.doesNotMatch(readFileSync(f, 'utf8'), /duration: ?\d/, f);
  }
});
test('every file that animates also checks Reduce Motion (or the admin motion switch)', () => {
  for (const f of walk('src')) {
    const s = readFileSync(f, 'utf8');
    if (!/Animated\.(timing|spring|loop|sequence)|LayoutAnimation\.configureNext/.test(s)) continue;
    assert.match(s, /useReduceMotion|reduceMotion\(|useMotion\(/, `${f} animates without a Reduce Motion check`);
  }
});
test('ONE motion scale matches the web table: fast 120-140, base 220-260, enter 320-420; one standard curve', () => {
  const s = readFileSync('src/theme/motionTokens.ts', 'utf8');
  assert.match(s, /SCALE = \{ fast: DUR\.micro, base: DUR\.quick, enter: DUR\.base \}/);
  assert.match(s, /micro: 140/); assert.match(s, /quick: 260/); assert.match(s, /base: 320/);
  assert.match(s, /standard: Easing\.bezier\(0\.2, 0\.7, 0\.2, 1\)/); assert.match(s, /LAYOUT_MS = SCALE\.enter/);
});
