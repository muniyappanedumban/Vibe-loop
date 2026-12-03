import { test } from 'node:test'; import assert from 'node:assert/strict'; import { readFileSync } from 'node:fs';
import { csp } from '../csp.ts';
const rule = (p: string, name: string) => p.split('; ').find(x => x.startsWith(name + ' ')) ?? '';
test('only its own scripts run, and data goes only to its own address and the API', () => {
  const p = csp('https://api.example.in/v1/');
  assert.equal(rule(p, 'script-src'), "script-src 'self'"); assert.equal(rule(p, 'connect-src'), "connect-src 'self' https://api.example.in");
});
test('held uploads and case files, shown from memory, still open', () => { for (const k of ['img-src', 'media-src']) assert.match(rule(csp(), k), / blob:/); });
test('the page itself has no inline script, which the rule would stop', () => assert.doesNotMatch(readFileSync('index.html', 'utf8'), /<script(?![^>]*src=)/));
