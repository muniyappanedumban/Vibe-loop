import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';

const src = readFileSync(new URL('../src/pages/UserAppSettings.tsx', import.meta.url), 'utf8');
const m = src.match(/h\.replace\((\/.*?\/i), ''\)/);

test('setting help text drops the build-ticket prefix', () => {
  assert.ok(m, 'plainHelp keeps one prefix pattern');
  const re = new RegExp(m![1].slice(1, -2), 'i');
  assert.equal('R164: how far back'.replace(re, ''), 'how far back');
  assert.equal("vlq #378: longest 'Full video'".replace(re, ''), "longest 'Full video'");
  assert.equal('Longest timer a Blink may use.'.replace(re, ''), 'Longest timer a Blink may use.');
});

test('setting rows show the plain name, not the code path', () => {
  assert.ok(!src.includes('<code>{s.path}</code>'));
});
