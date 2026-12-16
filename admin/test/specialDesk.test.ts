import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
const src = readFileSync(new URL('../src/pages/SpecialDesk.tsx', import.meta.url), 'utf8');
test('special accounts: every staff step exists and asks why', () => {
  for (const k of ['allow', 'refuse', 'renew', 'suspend', 'back', 'end', 'papers', 'change']) assert.ok(src.includes(`act('${k}'`), k);
  assert.ok(src.includes('The person reads this.'));
});
