// Skyline-on check 12 Dec #7: Hush Notifications crashed with React #185 because a store selector built a new array on every read.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
const src = readFileSync(new URL('../src/chat/screens/HushSettings.tsx', import.meta.url), 'utf8');
test('tone list is built outside the store selector', () => {
  assert.doesNotMatch(src, /useConfig\(\s*\w+\s*=>\s*offeredTones\(/);
  assert.match(src, /useMemo\(\(\) => offeredTones\(raw\), \[raw\]\)/);
});
