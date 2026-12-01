// R90: Edit Profile stays short: state is a type-to-find picker (≤ 6 matches), taglines show 6 then "More".
import { test } from 'node:test'; import assert from 'node:assert/strict'; import { readFileSync } from 'node:fs';
test('compact state and tagline pickers', () => {
  const s = readFileSync(new URL('../src/screens/EditProfile.tsx', import.meta.url), 'utf8');
  assert.ok(!/IN_STATES\.map\(x => <Chip/.test(s), 'no wall of 36 state chips'); assert.match(s, /<StatePicker value=\{f\.state\}/); assert.match(s, /TAGLINES\.slice\(0, 6\)/);
  assert.match(s, /\.slice\(0, limit\)/);
});
