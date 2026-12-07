import { test } from 'node:test';
import assert from 'node:assert/strict';
import { existsSync, readFileSync } from 'node:fs';
import { SECTION_NAMES } from '../src/publicWebsite.ts';
test('every website section the server knows has a plain name here', () => {
  const p = new URL('../../backend/app/site_settings.py', import.meta.url); if (!existsSync(p)) return;   // the server half is folded separately
  const keys = [...readFileSync(p, 'utf8').match(/^SECTIONS = \(([^)]*)\)/m)![1].matchAll(/"([a-z]+)"/g)].map(m => m[1]);
  assert.deepEqual(Object.keys(SECTION_NAMES).sort(), keys.sort());
});
