// Every money file the server can make has its button in the admin (pay_more.py FILES), and no button asks for one it can't make.
import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';

test('the list of money files is the server’s list', () => {
  const server = readFileSync(new URL('../../backend/app/pay_more.py', import.meta.url), 'utf8').match(/^FILES = \{(.*)\}$/m)![1];
  const page = readFileSync(new URL('../src/pages/PayEvents.tsx', import.meta.url), 'utf8').match(/FILES: \[string, string\]\[\] = \[([\s\S]*?)\]\];/)![1];
  const names = (s: string, re: RegExp) => [...s.matchAll(re)].map(m => m[1]).sort();
  assert.deepEqual(names(page, /\['([a-z0-9-]+)',/g), names(server, /"([a-z0-9-]+)":/g));
});
