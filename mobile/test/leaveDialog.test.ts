// R90: "Leave VibeLoop?" is our own sheet; Stay is the main button; the stock alert is gone.
import { test } from 'node:test'; import assert from 'node:assert/strict'; import { readFileSync } from 'node:fs';
test('leave dialog', () => {
  const b = readFileSync(new URL('../src/lib/backNav.ts', import.meta.url), 'utf8'); assert.ok(!/Alert\.alert\('Leave VibeLoop\?'/.test(b)); assert.match(b, /askLeave\(\)/);
  const d = readFileSync(new URL('../src/components/LeaveDialog.tsx', import.meta.url), 'utf8'); assert.match(d, /<Btn title="Stay" onPress=\{close\} \/>/); assert.match(d, /BackHandler\.exitApp\(\)/);
  assert.match(readFileSync(new URL('../App.tsx', import.meta.url), 'utf8'), /<LeaveDialog \/>/);
});
