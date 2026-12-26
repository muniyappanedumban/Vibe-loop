// Roadmap M94 quick shortcuts: a quick note (only while Notes & plans is on) and the privacy settings in one tap.
import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
const s = readFileSync(new URL('../src/components/QuickTaps.tsx', import.meta.url), 'utf8');
test('note and privacy taps exist; the note shows only with myPlans on', () => {
  assert.match(s, /key: 'note', label: 'Quick note', icon: 'calendar', route: 'MyPlans'/);
  assert.match(s, /key: 'privacy', label: 'Privacy', icon: 'shield', route: 'Settings', params: \{ section: 'privacy' \}/);
  assert.match(s, /t\.key !== 'note' \|\| \(cfg\.features as any\)\.myPlans === true\) && pageOpen\(cfg as any, t\.route\)/);
  assert.match(s, /TAPS\.some\(t => t\.key === k && open\(t\)\)/); assert.match(s, /TAPS\.filter\(open\)\.map/);      // what is offered is what can be shown
});
