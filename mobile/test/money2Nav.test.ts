import { test } from 'node:test';
import assert from 'node:assert/strict';
import * as __fs from 'node:fs';

const money2 = __fs.readFileSync(new URL('../src/screens/Money2.tsx', import.meta.url), 'utf8');
const app = __fs.readFileSync(new URL('../App.tsx', import.meta.url), 'utf8') + __fs.readFileSync(new URL('../src/navigation/routes.ts', import.meta.url), 'utf8') + __fs.readFileSync(new URL('../src/screens/extras/index.ts', import.meta.url), 'utf8');

test('every screen Money2 navigates to is registered in App.tsx', () => {
  const targets = [...money2.matchAll(/navigate\('([A-Za-z]+)'/g)].map(m => m[1]);
  assert.ok(targets.length > 0);
  for (const name of new Set(targets)) assert.match(app, new RegExp(`\\b${name}\\b`), `navigate('${name}') has no screen`);
});

test('no screen navigates to the unregistered Subscription screen', () => {
  for (const f of ['Money2.tsx', 'Earn.tsx', 'Extras.tsx']) {
    const src = __fs.readFileSync(new URL(`../src/screens/${f}`, import.meta.url), 'utf8');
    assert.doesNotMatch(src, /navigate\('Subscription'\)/, f);
  }
  assert.match(money2, /onDone=\{\(\) => navigation\.navigate\('BackstagePass'\)\}/);
});
