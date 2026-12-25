// Shared GET: one call for callers at the same time, reuse within the TTL, fresh after a save.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { sharedGet, dropShared } from '../src/lib/sharedGet.ts';
import { untr } from './untr';
import * as __fs from 'node:fs';
const __RFS = (path: Parameters<typeof __fs.readFileSync>[0], _enc?: unknown) => untr(String(__fs.readFileSync(path, 'utf8')));   // English text whether or not extract-strings ran

const counter = () => { let n = 0; return { get n() { return n; }, fetch: () => { n++; return Promise.resolve({ n }); } }; };

test('callers at the same time share one request', async () => {
  dropShared(); const c = counter();
  const [a, b, d] = await Promise.all([sharedGet('k1', c.fetch), sharedGet('k1', c.fetch), sharedGet('k1', c.fetch)]);
  assert.equal(c.n, 1); assert.deepEqual(a, b); assert.deepEqual(b, d);
});
test('an answer is reused within the TTL and fetched again after it', async () => {
  dropShared(); const c = counter(); let t = 1000; const now = () => t;
  await sharedGet('k2', c.fetch, 5000, now); t += 4000; await sharedGet('k2', c.fetch, 5000, now); assert.equal(c.n, 1);
  t += 2000; const r = await sharedGet<any>('k2', c.fetch, 5000, now); assert.equal(c.n, 2); assert.equal(r.n, 2);
});
test('a save drops the cached answer (by prefix), other keys stay', async () => {
  dropShared(); const c = counter(), o = counter();
  await sharedGet('hush:A', c.fetch); await sharedGet('other', o.fetch);
  dropShared('hush:'); await sharedGet('hush:A', c.fetch); await sharedGet('other', o.fetch);
  assert.equal(c.n, 2); assert.equal(o.n, 1);
});
test('a failure is not cached', async () => {
  dropShared(); let n = 0; const bad = () => { n++; return Promise.reject(new Error('x')); };
  await assert.rejects(sharedGet('k3', bad)); await assert.rejects(sharedGet('k3', bad)); assert.equal(n, 2);
});
test('every GET /me/hush-settings goes through the shared getter, and every PATCH drops it', () => {
  const src = (f: string) => __RFS(new URL('../src/' + f, import.meta.url), 'utf8');
  for (const f of ['chat/screens/HushSettings.tsx', 'chat/screens/PrivacyCheckup.tsx', 'chat/screens/Mood.tsx', 'screens/System.tsx', 'screens/ScreenProtection.tsx', 'lib/vibeLite.ts'])
    assert.doesNotMatch(src(f), /call(<[^>]*>)?\('(GET|PATCH)', '\/me\/hush-settings'/, f);
  const p = src('chat/hushPrefs.ts'); assert.match(p, /sharedGet/); assert.match(p, /patchHush[\s\S]*dropHush/);
});
