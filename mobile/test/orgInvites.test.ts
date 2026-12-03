// A business's invitation notice opens "OrgInvites": it must exist, answer both ways, and let a member leave again.
import { test } from 'node:test'; import assert from 'node:assert/strict'; import { readFileSync } from 'node:fs';
const s = readFileSync(new URL('../src/screens/OrgInvites.tsx', import.meta.url), 'utf8');
test('the notice\'s screen is registered', () => { assert.match(readFileSync(new URL('../src/screens/extras/index.ts', import.meta.url), 'utf8'), /ADDON_SCREENS, \{ OrgInvites \}/); });
test('accept, decline and leave reach the server; a refusal stays readable', () => {
  for (const r of [/\/org\/invites\/\$\{i\.orgId\}\/accept/, /\/org\/invites\/\$\{i\.orgId\}\/decline/, /'DELETE', `\/org\/members\/\$\{me\}`/, /why\.text/, /BirthDateCard show/]) assert.match(s, r);
  assert.match(s, /key=\{me \?\? ''\}/);      // another account sees nothing of the last one
});
