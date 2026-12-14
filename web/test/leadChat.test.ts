import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';

test('web lead chat calls the same consent-checked route as the app and hides on 404 (leadChat off)', () => {
  const src = readFileSync(new URL('../src/leadChat.tsx', import.meta.url), 'utf8');
  assert.match(src, /`\/business\/leads\/\$\{encodeURIComponent\(lid\)\}\/chat`/);
  assert.match(src, /status === 404\) \{ setState\('off'\)/);
  assert.match(readFileSync(new URL('../src/pages.tsx', import.meta.url), 'utf8'), /<LeadChatBtn lid=\{l\.id\} \/>/);
});
