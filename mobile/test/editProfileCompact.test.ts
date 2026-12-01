// R90: Edit Profile stays short: state is a type-to-find picker (≤ 6 matches), taglines show 6 then "More".
import { test } from 'node:test'; import assert from 'node:assert/strict'; import { readFileSync } from 'node:fs';
import { untr } from './untr';
import * as __fs from 'node:fs';
const __RFS = (path: Parameters<typeof __fs.readFileSync>[0], _enc?: unknown) => untr(String(__fs.readFileSync(path, 'utf8')));   // English text whether or not extract-strings ran
test('compact state and tagline pickers', () => {
  const s = __RFS(new URL('../src/screens/EditProfile.tsx', import.meta.url), 'utf8');
  assert.ok(!/IN_STATES\.map\(x => <Chip/.test(s), 'no wall of 36 state chips'); assert.match(s, /<StatePicker value=\{f\.state\}/); assert.match(s, /TAGLINES\.slice\(0, 6\)/);
  assert.match(s, /\.slice\(0, limit\)/);
});
