// R90: "Leave VibeLoop?" is our own sheet; Stay is the main button; the stock alert is gone.
import { test } from 'node:test'; import assert from 'node:assert/strict'; import { readFileSync } from 'node:fs';
import { untr } from './untr';
import * as __fs from 'node:fs';
const __RFS = (path: Parameters<typeof __fs.readFileSync>[0], _enc?: unknown) => untr(String(__fs.readFileSync(path, 'utf8')));   // English text whether or not extract-strings ran
test('leave dialog', () => {
  const b = __RFS(new URL('../src/lib/backNav.ts', import.meta.url), 'utf8'); assert.ok(!/Alert\.alert\('Leave VibeLoop\?'/.test(b)); assert.match(b, /askLeave\(\)/);
  const d = __RFS(new URL('../src/components/LeaveDialog.tsx', import.meta.url), 'utf8'); assert.match(d, /<Btn title="Stay" onPress=\{close\} \/>/); assert.match(d, /BackHandler\.exitApp\(\)/);
  assert.match(__RFS(new URL('../App.tsx', import.meta.url), 'utf8'), /<LeaveDialog \/>/);
});
