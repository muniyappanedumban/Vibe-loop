import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { readBody } from '../src/lib/bodyRead';
const cut = (ok: boolean, type: string | null, length: string | null = '900') => ({ ok, headers: { get: (n: string) => (n === 'content-type' ? type : n === 'content-length' ? length : null) }, json: () => Promise.reject(new SyntaxError('cut')) });
test('a read whose answer was cut is a failure, never an empty success', async () => {
  await assert.rejects(readBody(cut(true, 'application/json'), 'GET'));
  await assert.rejects(readBody(cut(true, 'application/json', null), 'GET'));
});
test('writes, refusals, empty and other answers stay as they were', async () => {
  assert.deepEqual(await readBody(cut(true, 'application/json'), 'POST'), {});
  assert.deepEqual(await readBody(cut(false, 'application/json'), 'GET'), {});
  assert.deepEqual(await readBody(cut(true, 'application/json', '0'), 'GET'), {});
  assert.deepEqual(await readBody(cut(true, null), 'GET'), {});
  assert.deepEqual(await readBody({ ...cut(true, 'application/json'), json: async () => ({ a: 1 }) }, 'GET'), { a: 1 });
});
test('every call of the app reads its answer this way', () => {
  const s = readFileSync(new URL('../src/lib/api.ts', import.meta.url), 'utf8'), at = s.indexOf('async function send<T>');
  assert.ok(at > 0); assert.match(s.slice(at, at + 4000), /const data = await readBody\(r, method\);/);
});
