// Owner release blocker (8 Dec): a broken design can never stop the app from opening. A crash while a design is on resets it to the default look.
import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';

const src = (p: string) => readFileSync(new URL(`../${p}`, import.meta.url), 'utf8');

test('the app error boundary falls back to the default design', () => {
  const s = src('src/components/SystemStates.tsx');
  assert.match(s, /componentDidCatch\(err: Error\)[\s\S]*fallbackToDefaultDesign\(\)/);
});

test('the fallback stores the default look and does nothing when the default is on', () => {
  const d = src('src/theme/designs.ts');
  assert.match(d, /export async function fallbackToDefaultDesign\(\)/);
  assert.match(d, /if \(!current \|\| current === 'current'\) return false;/);
  assert.match(d, /AsyncStorage\.setItem\(KEY, 'current'\)/);
});
