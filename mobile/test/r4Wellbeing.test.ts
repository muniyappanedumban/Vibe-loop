// R4 Wellbeing check (app side): usage minutes are reported only signed in, only with the admin switch on, at most 60 per send,
// to the app they were spent in; the Wellbeing screen reads and saves the person's own limits and shows the 7/30-day status.
import { test } from 'node:test'; import assert from 'node:assert/strict'; import { readFileSync } from 'node:fs';
const usage = readFileSync(new URL('../src/lib/usage.ts', import.meta.url), 'utf8');
const screen = readFileSync(new URL('../src/screens/Insights.tsx', import.meta.url), 'utf8');
test('usage is sent only when signed in, the admin switch is on and at least a whole minute passed; capped at 60', () => {
  assert.match(usage, /if \(minutes < 1 \|\| !useSession\.getState\(\)\.token \|\| !feature\('wellbeing'\)\) return;/);
  assert.match(usage, /const minutes = Math\.min\(60, Math\.floor\(pending\)\);/);
  assert.match(usage, /call\('POST', '\/me\/wellbeing\/usage', \{ minutes, module: lastModule === 'chat' \? 'hush' : 'glow' \}\)/);
});
test('offline never blocks the UI and minutes are counted only while the app is active', () => {
  assert.match(usage, /catch \{ \/\* offline: drop, never block the UI \*\/ \}/); assert.match(usage, /if \(s === 'active'\) \{ if \(since === null\) since = Date\.now\(\); \}/);
});
test('the Wellbeing screen reads /me/wellbeing and the 7 or 30 day status, and saves with PUT then refreshes', () => {
  assert.match(screen, /useLoad<any>\('\/me\/wellbeing'\)/); assert.match(screen, /\/me\/wellbeing\/status\?days=\$\{span\}/);
  assert.match(screen, /call\('PUT', '\/me\/wellbeing', patch\)\); st\.reload\(\)/); assert.match(screen, /useState<7 \| 30>\(7\)/);
});
