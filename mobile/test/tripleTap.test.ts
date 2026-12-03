import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { tripleTap } from '../src/lib/tripleTap.ts';
const run = (taps: [number, number, number][]) => { let t = 0; const f = tripleTap(() => t); return taps.map(([at, x, y]) => { t = at; return f(x, y); }); };
test('three quick taps in one place; not slow ones, not ones far apart, and it starts again after', () => {
  assert.deepEqual(run([[0, 10, 10], [200, 12, 9], [400, 11, 14], [500, 11, 14]]), [false, false, true, false]);
  assert.deepEqual(run([[0, 10, 10], [500, 10, 10], [1000, 10, 10]]), [false, false, false]);
  assert.deepEqual(run([[0, 10, 10], [100, 300, 10], [200, 10, 400]]), [false, false, false]);
});
test('the vault: strict switch, only while something hidden is shown, never in a call, locked before it leaves, and no way back to it', () => {
  const s = readFileSync('src/components/VaultGate.tsx', 'utf8');
  assert.match(s, /vaultTap === true/); assert.match(s, /const hides = tapOn && !inside && !covered && !!v\.open && \(!!chat \|\| screen === 'HushVault'\)/); assert.match(s, /!inCall\(\)/);
  assert.match(s, /useVault\.getState\(\)\.lock\(\); let n = navigation; while \(n\?\.getParent\?\.\(\)\) n = n\.getParent\(\); n\?\.reset\?\.\(\{ index: 0, routes: \[\{ name: 'ChatMain' \}\] \}\)/);
});
