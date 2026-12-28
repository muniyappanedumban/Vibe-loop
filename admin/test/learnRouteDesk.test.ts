// R186 Learn Route admin page: every call that changes something sends a reason the server requires (DecideIn / reason fields).
import { test } from 'node:test'; import assert from 'node:assert/strict'; import { readFileSync } from 'node:fs';

const src = readFileSync(new URL('../src/pages/LearnRouteDesk.tsx', import.meta.url), 'utf8');

test('the starter categories send a written note, nothing is typed', () => {
  assert.match(src, /noted\('add the 20 starter categories'\)/);
  assert.match(src, /'\/admin\/learn-route\/categories\/starter', \{ method: 'POST', body: \{ reason \} \}/);
});

test('every POST or PUT of the page carries a reason', () => {
  const at = [...src.matchAll(/method: '(POST|PUT)'/g)].map(m => m.index ?? 0);
  assert.ok(at.length >= 4);
  for (const i of at) assert.match(src.slice(i, i + 300), /\breason\b/, src.slice(i, i + 120));
});
