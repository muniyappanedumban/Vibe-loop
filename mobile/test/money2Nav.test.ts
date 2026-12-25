import { test } from 'node:test';
import assert from 'node:assert/strict';
import * as __fs from 'node:fs';
import { untr } from './untr';
import * as __fs from 'node:fs';
const __RFS = (path: Parameters<typeof __fs.readFileSync>[0], _enc?: unknown) => untr(String(__fs.readFileSync(path, 'utf8')));   // English text whether or not extract-strings ran

const money2 = __fs.readFileSync(new URL('../src/screens/Money2.tsx', import.meta.url), 'utf8');
const app = __fs.readFileSync(new URL('../App.tsx', import.meta.url), 'utf8') + __fs.readFileSync(new URL('../src/navigation/routes.ts', import.meta.url), 'utf8') + __fs.readFileSync(new URL('../src/screens/extras/index.ts', import.meta.url), 'utf8');

test('every screen Money2 navigates to is registered in App.tsx', () => {
  const targets = [...money2.matchAll(/navigate\('([A-Za-z]+)'/g)].map(m => m[1]);
  assert.ok(targets.length > 0);
  for (const name of new Set(targets)) assert.match(app, new RegExp(`\\b${name}\\b`), `navigate('${name}') has no screen`);
});

test('My plan opens the page where a plan is seen, changed and cancelled', () => {
  assert.match(app, /Subscription: MyPlan/);
  for (const [f, n] of [['Money2.tsx', 2], ['Earn.tsx', 1], ['Extras.tsx', 1]] as const) {
    const src = __fs.readFileSync(new URL(`../src/screens/${f}`, import.meta.url), 'utf8'); assert.equal((src.match(/navigate\('Subscription'\)/g) ?? []).length, n, f);
  }
});
