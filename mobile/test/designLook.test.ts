// R108: four designs look different in shape, not only colour; today's look is untouched.
import { test } from 'node:test'; import assert from 'node:assert/strict'; import { readFileSync } from 'node:fs';
import { cardLook } from '../src/theme/designLook';
import { untr } from './untr';
import * as __fs from 'node:fs';
const __RFS = (path: Parameters<typeof __fs.readFileSync>[0], _enc?: unknown) => untr(String(__fs.readFileSync(path, 'utf8')));   // English text whether or not extract-strings ran
test('today\'s look adds nothing', () => { assert.equal(cardLook(null, false), null); assert.equal(cardLook(undefined, true), null); });
test('Stage floats, Tiles is flat, Aura is glass', () => {
  const s = cardLook('stage', false)!, t = cardLook('tiles', false)!, a = cardLook('aura', false)!;
  assert.ok((s.shadowOpacity as number) > 0 && s.borderWidth === 0); assert.equal(t.shadowOpacity, 0); assert.match(String(a.backgroundColor), /rgba/);
  assert.notDeepEqual(s, t); assert.notDeepEqual(t, a); const f = cardLook('saffron', false)!; assert.equal(f.borderRadius, 8); assert.notDeepEqual(f, t);
});
test('every Card follows the design', () => { assert.match(__RFS(new URL('../src/components/UI.tsx', import.meta.url), 'utf8'), /cardLook\(design\(\), isDark\(\)\)/); });
