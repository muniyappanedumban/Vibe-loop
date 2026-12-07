import { test } from 'node:test'; import assert from 'node:assert/strict'; import { readFileSync } from 'node:fs';
import { canShareScreen as can } from '../src/lib/canShareScreen';
test('the share button shows only where sharing can work', () => {
  assert.deepEqual([can('web', 0), can('android', 28), can('android', 29), can('android', 35), can('ios', '18.1')], [true, true, false, false, false]);
  assert.match(readFileSync(new URL('../src/chat/screens/GroupCall.tsx', import.meta.url), 'utf8'), /rooms && shareWorks && /);
});
