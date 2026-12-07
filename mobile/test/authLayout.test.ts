// R106b: sign-in / sign-up / welcome layout per design. No design on = exactly today's layout.
import { test } from 'node:test'; import assert from 'node:assert/strict'; import { readFileSync } from 'node:fs';
import { authLayout, authPanel } from '../src/theme/authLook';
import { DESIGN_NAMES } from '../src/theme/designs';
test('no design: no panel, no lift, no tab shape, art first, left words', () => {
  assert.deepEqual(authLayout(null), { panel: null, lift: 0, seg: null, copyFirst: false, center: false, points: null });
  assert.equal(authPanel(null, false, '#fff'), undefined); assert.equal(authPanel(null, true, '#000'), undefined);
});
test('all the designs are laid out differently from today and from each other', () => {
  const all = DESIGN_NAMES.map(d => JSON.stringify([authLayout(d), authPanel(d, false, '#fff')]));
  assert.equal(new Set(all).size, DESIGN_NAMES.length); assert.ok(!all.includes(JSON.stringify([authLayout(null), undefined])));
});
test('tabs stay at least 44 high, and code boxes may shrink inside a panel (320 dp phones)', () => {
  for (const d of DESIGN_NAMES) assert.ok(Number(authLayout(d).seg?.height) >= 44, d);
  const si = readFileSync(new URL('../src/screens/SignIn.tsx', import.meta.url), 'utf8');
  assert.match(si, /authLayout\(design\(\)\)\.panel && \{ flexShrink: 1/);
  assert.equal((si.match(/authLayout\(design\(\)\)\.seg/g) ?? []).length, 2);
});
