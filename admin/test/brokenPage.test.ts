import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { isGone, loadAgain } from '../src/brokenPage.ts';

test('a page whose file did not come is told from a page that broke, in the words of every browser', () => {
  for (const m of ['Failed to fetch dynamically imported module: https://x/assets/RjiAi-7gK3PetS.js', 'error loading dynamically imported module: https://x/a.js', 'Importing a module script failed.', "'text/html' is not a valid JavaScript MIME type.", 'Unable to preload CSS for /assets/a.css'])
    assert.ok(isGone(new TypeError(m)), m);
  for (const e of [new TypeError("Cannot read properties of undefined (reading 'find')"), 'Load failed', null, undefined]) assert.ok(!isGone(e), String(e));
});
test('the new version loads by itself once a minute at most, and only when the server answers', async () => {
  let now = 1_000_000, loads = 0, up = true; const kept = new Map<string, string>();
  const b = () => ({ answers: async () => up, keep: { getItem: (k: string) => kept.get(k) ?? null, setItem: (k: string, v: string) => { kept.set(k, v); } }, now: () => now, load: () => { loads++; } });
  up = false; assert.equal(await loadAgain(b), false); up = true;
  assert.equal(await loadAgain(b), true); assert.equal(await loadAgain(b), false); now += 59_000; assert.equal(await loadAgain(b), false); now += 2_000; assert.equal(await loadAgain(b), true); assert.equal(loads, 2);
  assert.equal(await loadAgain(() => { throw new Error('no storage'); }), false);
  assert.equal(await loadAgain(() => ({ ...b(), now: () => now + 120_000, answers: async () => { throw new Error('offline'); } })), false);
});
test('the panel and the web app both stand inside the guard, with one rule', () => {
  const read = (p: string) => readFileSync(new URL(`../../${p}`, import.meta.url), 'utf8');
  assert.equal(read('web/src/brokenPage.ts'), read('admin/src/brokenPage.ts'));
  for (const a of ['admin', 'web']) { const app = read(`${a}/src/App.tsx`) + (a === 'web' ? read('web/src/workspace.tsx') : ''), main = read(`${a}/src/main.tsx`);      // the web app's pages sit in workspace.tsx since the split load
    assert.ok(/<PageGuard at=\{.{1,40}\}><Suspense/.test(app), `${a}: the page`); assert.ok(/<PageGuard>\s*<App \/>/.test(main), `${a}: the whole`); assert.ok(main.includes('/client-errors'), `${a}: the fault is told`); }
});
