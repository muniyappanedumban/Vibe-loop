import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { fileURLToPath } from 'node:url';
import { canServer } from '../src/lib/capabilities.ts';

test('only an explicit true counts', () => {
  assert.equal(canServer({ capabilities: { deactivate: true } }, 'deactivate'), true);
  for (const c of [undefined, null, {}, { capabilities: null }, { capabilities: {} }, { capabilities: { deactivate: false } }, { capabilities: { deactivate: 'true' } }, { capabilities: { deactivate: 1 } },
    { features: { deactivate: true } }, { capabilities: Object.create({ deactivate: true }) }]) assert.equal(canServer(c, 'deactivate'), false);
});
test('the button and the screen both ask', () => {
  const s = readFileSync(fileURLToPath(new URL('../src/screens/Privacy.tsx', import.meta.url)), 'utf8');
  const btn = s.indexOf('Deactivate instead'); assert.ok(btn > 0 && /canDeactivate \? <Btn[^\n]*Deactivate instead[^\n]*: null\}/.test(s));
  assert.match(s.slice(s.indexOf('export function DeactivateAccount')), /if \(!canDeactivate\) return/);
});
