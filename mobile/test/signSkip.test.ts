// PUT /keys/sign answered 409 "This device has no device id" on every start for a sign-in without a device id (seen in the web app walk, 27 Dec).
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { fileURLToPath } from 'node:url';
import { noDeviceId, noteNoSign, signedInAgain, skipSign, type Kept } from '../src/lib/signSkip.ts';
const src = (p: string) => readFileSync(fileURLToPath(new URL('../src/' + p, import.meta.url)), 'utf8');
const mem = () => { const m = new Map<string, string>(); const k: Kept = { get: async x => m.get(x) ?? null, set: async (x, v) => { m.set(x, v); }, remove: async x => { m.delete(x); } }; return { m, k }; };
const no = { status: 409, message: 'This device has no device id' };
test('only the answer "no device id" is remembered; a device limit or a server fault is asked again', async () => { const { k, m } = mem();
  for (const e of [{ status: 409, message: 'This account is on its 5-device limit' }, { status: 500, message: 'This device has no device id' }, { status: 404, message: 'Not available' }, new Error('Network request failed'), null]) { assert.equal(noDeviceId(e), false); assert.equal(await noteNoSign(k, 'A', e), false); }
  assert.equal(m.size, 0); assert.equal(await skipSign(k, 'A'), false); assert.equal(await noteNoSign(k, 'A', no), true); assert.equal(await skipSign(k, 'A'), true); });
test('it is kept per account, and a new sign-in asks again', async () => { const { k } = mem(); await noteNoSign(k, 'A', no);
  assert.equal(await skipSign(k, 'B'), false); await signedInAgain(k, 'B'); assert.equal(await skipSign(k, 'A'), true); await signedInAgain(k, 'A'); assert.equal(await skipSign(k, 'A'), false); });
test('storage that fails never stops the keys: asked as before', async () => { const bad: Kept = { get: async () => { throw new Error('x'); }, set: async () => { throw new Error('x'); }, remove: async () => { throw new Error('x'); } };
  assert.equal(await skipSign(bad, 'A'), false); assert.equal(await noteNoSign(bad, 'A', no), true); await signedInAgain(bad, 'A'); });
test('the app asks the note before it signs, notes the answer, and forgets it at sign-in', () => { const e = src('chat/e2ee.ts'), s = src('lib/sync.ts');
  assert.match(e, /signing = \(await skipSign\(kept, id\)\) \? Promise\.resolve\(\) : call<\{ deviceId: string \}>\('PUT', '\/keys\/sign'/); assert.match(e, /\.catch\(e => \{ void noteNoSign\(kept, id, e\); \}\)/);
  assert.match(s, /saveAccountToken\(toAccount\(r\.user\), r\.token, r\.refreshToken\);[^\n]*require\('\.\/signSkip'\)\.signedInAgain\(require\('\.\/keptPlain'\)\.kept, r\.user\.id\); await bootstrap\(\)/); });
