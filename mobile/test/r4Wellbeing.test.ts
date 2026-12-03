// R4 Wellbeing check (app side). The rule is pure (lib/usageRule.ts) and tested directly; the reporter and screen are checked by source.
import { test } from 'node:test'; import assert from 'node:assert/strict'; import { readFileSync } from 'node:fs';
import { usageStep } from '../src/lib/usageRule';
const usage = readFileSync(new URL('../src/lib/usage.ts', import.meta.url), 'utf8');
const screen = readFileSync(new URL('../src/screens/Insights.tsx', import.meta.url), 'utf8');
test('a missing or non-true switch reports nothing (privacy: the old !== false check reported before app-config loaded)', () => {
  for (const f of [undefined, null, {}, { wellbeing: 'true' }, { wellbeing: 1 }, { wellbeing: false }]) assert.deepEqual(usageStep(12.5, true, f as any), { send: 0, keep: 0 });
});
test('signed out or switch off drops the counted minutes, so switching on later never sends old time', () => {
  assert.deepEqual(usageStep(45, false, { wellbeing: true }), { send: 0, keep: 0 });
  assert.deepEqual(usageStep(45, true, {}), { send: 0, keep: 0 });
});
test('on: whole minutes only, at most 60 per send, the rest kept', () => {
  assert.deepEqual(usageStep(0.6, true, { wellbeing: true }), { send: 0, keep: 0.6 });
  assert.deepEqual(usageStep(7.25, true, { wellbeing: true }), { send: 7, keep: 0.25 });
  assert.deepEqual(usageStep(130, true, { wellbeing: true }), { send: 60, keep: 70 });
});
test('the reporter uses the rule and never the loose feature() check; minutes go to the app they were spent in', () => {
  assert.match(usage, /usageStep\(pending, !!useSession\.getState\(\)\.token, useConfig\.getState\(\)\.cfg\.features as any\)/); assert.doesNotMatch(usage, /feature\('wellbeing'\)/);
  assert.match(usage, /call\('POST', '\/me\/wellbeing\/usage', \{ minutes, module: lastModule === 'chat' \? 'hush' : 'glow' \}\)/);
  assert.match(usage, /catch \{ \/\* offline: drop, never block the UI \*\/ \}/);
});
test('the Wellbeing screen reads /me/wellbeing and the 7 or 30 day status, and saves with PUT then refreshes', () => {
  assert.match(screen, /useLoad<any>\('\/me\/wellbeing'\)/); assert.match(screen, /\/me\/wellbeing\/status\?days=\$\{span\}/);
  assert.match(screen, /call\('PUT', '\/me\/wellbeing', patch\)\); st\.reload\(\)/);
});
