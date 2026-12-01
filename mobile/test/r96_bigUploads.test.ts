import test from 'node:test';
import assert from 'node:assert/strict';
import { uploadLoop, uploadMax, sizeLabel, DEFAULT_MAX_UPLOAD } from '../src/lib/uploadLoop.ts';
import { untr } from './untr';
import * as __fs from 'node:fs';
const __RFS = (path: Parameters<typeof __fs.readFileSync>[0], _enc?: unknown) => untr(String(__fs.readFileSync(path, 'utf8')));   // English text whether or not extract-strings ran
// R96 app half (vibeloop7): admin maximum precedence, resume from the server's `received`, early over-limit refusal, per-chunk SHA header.

test('config precedence: uploadMaxBytes > 0 wins over uploadMaxMB; 0 falls back to MB; nothing → 1 GB', () => {
  assert.equal(uploadMax({ uploadMaxBytes: 10 * 1024 ** 3, uploadMaxMB: 500 }), 10 * 1024 ** 3);
  assert.equal(uploadMax({ uploadMaxBytes: 0, uploadMaxMB: 500 }), 500 * 1024 * 1024);
  assert.equal(uploadMax({}), DEFAULT_MAX_UPLOAD);
  assert.equal(uploadMax(null), DEFAULT_MAX_UPLOAD);
});

function srv(file: Uint8Array, o: { failSha?: number; completeStatus?: number } = {}) {
  const ups: Record<string, { size: number; got: number }> = {}; const shas: (string | undefined)[] = []; let bad = o.failSha ?? -1; let calls = 0;
  return { ups, shas, calls: () => calls, deps: {
    size: async () => file.length,
    read: async (off: number, len: number) => { const b = file.slice(off, off + len); return { body: b, bytes: b.length }; },
    create: async (size: number) => { calls++; ups.u1 = { size, got: 0 }; return { uploadId: 'u1', received: 0 }; },
    status: async (id: string) => { const u = ups[id]; if (!u) throw { status: 404 }; return { received: u.got, size: u.size }; },
    hash: async (b: any) => 'h' + b.length,
    put: async (id: string, off: number, b: Uint8Array, sha?: string) => { calls++; shas.push(sha); const u = ups[id];
      if (off !== u.got) return { status: 409, received: u.got };
      if (bad-- === 0) return { status: 422, received: u.got, detail: 'Chunk checksum mismatch' };
      u.got += b.length; return { status: 200, received: u.got }; },
    complete: async () => { if (o.completeStatus) throw { status: o.completeStatus }; return { url: '/media/x' }; },
  } };
}

test('resume offset: a saved session continues from GET /uploads/{id}.received, not from 0', async () => {
  const f = new Uint8Array(10).fill(7); const s = srv(f); s.ups.u1 = { size: 10, got: 6 }; const offs: number[] = [];
  const d = { ...s.deps, put: async (id: string, off: number, b: Uint8Array, sha?: string) => { offs.push(off); return s.deps.put(id, off, b, sha); } };
  const r = await uploadLoop(d as any, { uploadId: 'u1', received: 2 }, () => {}, { chunk: 4, max: 100 });
  assert.deepEqual(offs, [6]); assert.equal(r.url, '/media/x');
});

test('checksum mismatch (422 with received) resends the same chunk; each PUT carries the chunk SHA', async () => {
  const s = srv(new Uint8Array(8), { failSha: 0 });
  await uploadLoop(s.deps as any, {}, () => {}, { chunk: 4, max: 100 });
  assert.equal(s.ups.u1.got, 8); assert.deepEqual(s.shas, ['h4', 'h4', 'h4']);
});

test('over the admin max: refused before anything is sent, with both sizes in the message', async () => {
  const s = srv(new Uint8Array(3000));
  await assert.rejects(uploadLoop(s.deps as any, {}, () => {}, { chunk: 1024, max: 2048 }), (e: any) => e.status === 413 && /Files can be up to 2 KB/.test(e.message));
  assert.equal(s.calls(), 0);
  assert.equal(sizeLabel(5 * 1024 ** 3), '5 GB');
});

test('complete 413 (admin lowered the max meanwhile) forgets the session so the next try starts again', async () => {
  const s = srv(new Uint8Array(4), { completeStatus: 413 }); const states: any[] = [];
  await assert.rejects(uploadLoop(s.deps as any, {}, x => states.push(x), { chunk: 4, max: 100 }));
  assert.deepEqual(states.at(-1), {});
});

test('pure-JS SHA-256 matches the standard vectors (used when the device has no WebCrypto)', async () => {
  const { sha256Hex } = await import('../src/lib/sha256Bytes.ts');
  const { createHash } = await import('node:crypto');
  assert.equal(sha256Hex(new TextEncoder().encode('abc')), 'ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad');
  assert.equal(sha256Hex(new Uint8Array(0)), 'e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855');
  const big = new Uint8Array(5 * 1024 * 1024 + 3).map((_, i) => (i * 31) & 255);
  assert.equal(sha256Hex(big), createHash('sha256').update(big).digest('hex'));
});

test('photo/video maxima and the hint come from config (defaults 5/50, server bounds 50/200)', async () => {
  const src = await import('node:fs').then(f => f.readFileSync(new URL('../src/lib/uploadQuality.ts', import.meta.url), 'utf8'));
  assert.doesNotMatch(src, /5 MB photo \/ 50 MB video|Photos up to 5 MB, videos up to 50 MB/);   // no hard-coded hint left
  const { mediaLimitsMB: fn } = await import('../src/lib/uploadLoop.ts');
  assert.deepEqual(fn(undefined), { photo: 5, video: 50 });
  assert.deepEqual(fn({ photoUploadMaxMB: 20, videoUploadMaxMB: 150 }), { photo: 20, video: 150 });
  assert.deepEqual(fn({ photoUploadMaxMB: 999, videoUploadMaxMB: 999 }), { photo: 50, video: 200 });
});
