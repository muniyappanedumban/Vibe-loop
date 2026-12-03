import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { openOnce } from '../src/chat/openOnce.ts';
import { untr } from './untr';
import * as __fs from 'node:fs';
const __RFS = (path: Parameters<typeof __fs.readFileSync>[0], _enc?: unknown) => untr(String(__fs.readFileSync(path, 'utf8')));   // English text whether or not extract-strings ran

const link = { mediaUrl: '/m/1?sig=x' };
test('a Zap link survives a refresh that rejects or throws', async () => {
  let n = 0;
  assert.equal(await openOnce(async () => link, async () => { n++; throw new Error('offline'); }), link);
  assert.equal(await openOnce(async () => link, () => { n++; throw new Error('sync'); }), link);
  await new Promise(r => setTimeout(r, 0)); assert.equal(n, 2);
});
test('a refresh that never answers does not hold the link back', { timeout: 1000 }, async () => {
  assert.equal(await openOnce(async () => link, () => new Promise(() => {})), link);
});
test('a failed open is reported and refreshes nothing', async () => {
  let n = 0; await assert.rejects(openOnce(async () => { throw new Error('gone'); }, async () => { n++; }), /gone/);
  await new Promise(r => setTimeout(r, 0)); assert.equal(n, 0);
});
test('chat.openSnap goes through openOnce', () => {
  const l = __RFS(new URL('../src/chat/useChat.ts', import.meta.url), 'utf8').split('\n').find(x => x.includes('async openSnap('))!;
  assert.match(l, /openOnce\(/); assert.doesNotMatch(l, /await chat\.(refreshMsg|openConv)/);
});
