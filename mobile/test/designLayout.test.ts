// R110 key layouts: Stage, Tiles and Aura draw their own Glow tab bar and backdrop; switching a design off restores today exactly.
import { test } from 'node:test'; import assert from 'node:assert/strict'; import { readFileSync } from 'node:fs';
import { barFor, ambientFor, cardLook } from '../src/theme/designLook';
import { motionStyle } from '../src/theme/designMotion';
import { authLook } from '../src/theme/authLook';
test('every design has its own bar (Saffron, Clean light, Midnight added by vibeloop4, R110); no design = today\'s bar', () => {
  for (const d of ['stage', 'tiles', 'aura', 'saffron', 'clean', 'midnight'] as const) assert.equal(barFor(d), d);
  for (const d of [null, undefined, 'current', 'other'] as any[]) assert.equal(barFor(d), null);
  assert.ok(ambientFor('midnight', true)); assert.equal(ambientFor('saffron', true), null); assert.equal(ambientFor('clean', false), null);
  const b = readFileSync(new URL('../src/navigation/DesignTabBar.tsx', import.meta.url), 'utf8');
  assert.ok(b.indexOf("if (kind === 'saffron' || kind === 'clean')") > b.indexOf('const tab = '));   // helpers defined before use
  assert.match(b, /accessibilityRole="tab" accessibilityState=\{\{ selected: it\.focused \}\}/);
});
test('design off = today exactly: no bar, no backdrop, no card shape, today\'s motion and first screens', () => {
  assert.equal(barFor(null), null); assert.equal(ambientFor(null, false), null); assert.equal(ambientFor(null, true), null); assert.equal(cardLook(null, true), null);
  assert.equal(motionStyle(null).ms, null); assert.equal(authLook(null).heroRadius, 30);
});
test('the tab bar and the screen read the design', () => {
  assert.match(readFileSync(new URL('../src/navigation/TabBar.tsx', import.meta.url), 'utf8'), /const bar = barFor\(design\(\)\)/);
  const ui = readFileSync(new URL('../src/components/UI.tsx', import.meta.url), 'utf8'); assert.match(ui, /ambientFor\(dsg, isDark\(\)\)/); assert.match(ui, /dsg === 'tiles' && \{ paddingRight: \(pad \? S\.lg \+ 4 : 0\) \+ 64 \}/);
});
