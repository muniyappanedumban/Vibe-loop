import test from 'node:test';
import assert from 'node:assert/strict';
import { nextDelay, within, putOnce, MAX_TRIES } from '../src/lib/retryPolicy.ts';
import { realFile, pickProblem } from '../src/lib/fileKind.ts';
import { uploadLoop, UploadError } from '../src/lib/uploadLoop.ts';

const B = (s: string | number[]) => Uint8Array.from(typeof s === 'string' ? [...s].map(c => c.charCodeAt(0)) : s);
const JPG = B([0xff, 0xd8, 0xff, 0xe0]), FT = (b: string) => B('\0\0\0\x18ftyp' + b);
test('a 401 in mid-upload renews the session once and sends the same chunk again', async () => {
  const L = () => new Error('later'); let k = 0;
  await assert.rejects(putOnce(async () => ({ status: (k++, 401) }), async () => 'later', L), /later/); assert.equal(k, 1);
  k = 0; await assert.rejects(putOnce(async () => ({ status: (k++, 401) }), async () => ({ found: true }), L), /later/); assert.equal(k, 2);
  k = 0; assert.equal((await putOnce(async () => ({ status: ++k === 1 ? 401 : 200 }), async () => ({ found: true }), L)).status, 200);
  let n = 0, renewed = 0; const r = await putOnce(async () => ({ status: ++n === 1 ? 401 : 200 }), async () => { renewed++; return { token: 'tok' }; }, L);
  assert.deepEqual([r.status, n, renewed], [200, 2, 1]);
  n = 0; const bad = await putOnce(async () => ({ status: (n++, 401) }), async () => ({ token: 'tok' }), L); assert.deepEqual([bad.status, n], [401, 2]);   // once only
  n = 0; await putOnce(async () => ({ status: (n++, 401) }), async () => 'refused', L); assert.equal(n, 1);                                         // signed out: no resend
});
test('a request that never answers still ends', async () => {
  await assert.rejects(within(20, () => new Promise(() => {}), () => new UploadError(408, 'slow')), /slow/);
  assert.equal(await within(1000, async () => 7, () => new Error('x')), 7);
});
test('429 and 5xx wait longer each time, honour Retry-After, and stop', () => {
  const w = Array.from({ length: MAX_TRIES }, (_, i) => nextDelay(503, i)!); assert.ok(w.every((x, i) => x && (!i || x >= w[i - 1])));
  assert.equal(nextDelay(503, MAX_TRIES), null); assert.equal(nextDelay(429, 0, 60), 60_000); assert.equal(nextDelay(429, 0, 99_999), 3_600_000);
  for (const s of [400, 403, 404, 409, 413, 415, 451, 507, undefined]) assert.equal(nextDelay(s, 0), null);
  assert.ok(nextDelay(401, 0)); assert.equal(nextDelay(401, 1), null);
});
test('a slow network sends smaller pieces next time and still sends every byte', async () => {
  const file = Uint8Array.from({ length: 1_300_000 }, (_, i) => i % 251); const got: number[] = []; const sizes: number[] = []; let st: any = {}; let first = true;
  const d: any = { size: async () => file.length, read: async (o: number, l: number) => ({ body: file.slice(o, o + l), bytes: Math.min(l, file.length - o) }),
    create: async () => ({ uploadId: 'a', received: 0 }), status: async () => ({ received: got.length, size: file.length }),
    put: async (_: string, __: number, b: Uint8Array) => { sizes.push(b.length); if (first) { first = false; throw new UploadError(408, 'slow'); } for (const x of b) got.push(x); return { status: 200, received: got.length }; }, complete: async () => 'ok' };
  const o = { chunk: 1_000_000, max: 1e9 };
  await assert.rejects(uploadLoop(d, st, s => { st = s; }, o), /slow/); assert.equal(await uploadLoop(d, st, s => { st = s; }, o), 'ok');
  assert.deepEqual(sizes, [1_000_000, 500_000, 500_000, 300_000]); assert.equal(got.length, file.length);
});
test('Retry-After reaches the outbox', async () => {
  const d: any = { size: async () => 1, read: async () => ({ body: B('x'), bytes: 1 }), create: async () => ({ uploadId: 'a' }), put: async () => ({ status: 429, detail: 'slow down', retryAfter: 30 }) };
  await assert.rejects(uploadLoop(d, {}, () => {}, { chunk: 9, max: 9 }), (e: any) => e.status === 429 && e.retryAfter === 30);
});
test('name and type follow the bytes', () => {
  assert.deepEqual(realFile('IMG.png', JPG), { name: 'IMG.jpg', mime: 'image/jpeg' });
  assert.deepEqual(realFile('a.jpeg', JPG), { name: 'a.jpeg', mime: 'image/jpeg' });
  assert.deepEqual(realFile('v.m4v', FT('M4V ')), { name: 'v.mp4', mime: 'video/mp4' });
  assert.deepEqual(realFile('v.mov', FT('isom')), { name: 'v.mov', mime: 'video/quicktime' });
  assert.deepEqual(realFile('voice.m4a', FT('M4A ')), { name: 'voice.m4a', mime: 'audio/mp4' });
  assert.deepEqual(realFile('photo', JPG), { name: 'photo.jpg', mime: 'image/jpeg' });
  for (const [n, h] of [['a.jpg', FT('heic')], ['a.heic', FT('heic')], ['a.jpg', B('PK\x03\x04')], ['a.exe', B('MZ')], ['a.jpg', B('hello')], ['a.csv', B('a,b')]] as const) assert.ok('error' in realFile(n, h), n);
  assert.deepEqual(realFile('r.docx', B('PK\x03\x04')).hasOwnProperty('error'), false);
});
test('the picker refuses what the server would refuse, and says what to do', () => {
  for (const n of ['a.jpg', 'a.PDF', 'a.docx', 'clip.m4v', 'noext']) assert.equal(pickProblem(n), null, n);
  assert.match(pickProblem('a.heic')!, /JPG/); assert.match(pickProblem('a.doc')!, /DOCX/); assert.match(pickProblem('a.apk')!, /can’t be sent/);
});
