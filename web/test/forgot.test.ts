import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
const src = readFileSync(new URL('../src/forgot.tsx', import.meta.url), 'utf8');
const pages = readFileSync(new URL('../src/pages.tsx', import.meta.url), 'utf8');
test('forgot password: asks for a code, then resets; 404 (switch off) points to sign-in codes', () => {
  assert.match(src, /'\/auth\/password-forgot'/); assert.match(src, /'\/auth\/password-forgot\/reset'/);
  assert.match(src, /status === 404/);
  assert.match(pages, /Forgot password\?/);
});
