// Every picture a built page names is in the build (17 Dec: one page still asked for a picture that had been taken away).
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { existsSync, readFileSync, readdirSync } from 'node:fs';
import { join } from 'node:path';

const dist = new URL('../../dist', import.meta.url).pathname;
test('every picture a built page names exists', () => {
  const pages = readdirSync(dist, { recursive: true }).map(String).filter(f => f.endsWith('.html'));
  assert.ok(pages.length > 10, 'the site is built first');
  const missing = new Set();
  for (const f of pages) for (const [u] of readFileSync(join(dist, f), 'utf8').matchAll(/\/screens\/[\w\-/]+\.(?:jpg|webp|png|avif)/g)) if (!existsSync(join(dist, u))) missing.add(`${f}: ${u}`);
  assert.deepEqual([...missing], []);
});
