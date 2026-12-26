import { test } from 'node:test';
import assert from 'node:assert/strict';
import nacl from 'tweetnacl';
import { cleanMeta, maySeal, packMedia, parseMedia, seal, unseal, MAGIC } from '../src/chat/sealMediaCore';

const f = { url: '/media/ab12.vlenc', key: 'A'.repeat(43) + '=', mime: 'image/jpeg', name: 'p.jpg', size: 10 };
test('sealed bytes start with the magic and open only with their key, unchanged', () => {
  const k = nacl.randomBytes(32), data = new Uint8Array([1, 2, 3, 4, 5]); const s = seal(data, k);
  assert.deepEqual([...s.subarray(0, MAGIC.length)], [...MAGIC]);
  assert.deepEqual([...unseal(s, k)!], [1, 2, 3, 4, 5]);
  assert.equal(unseal(s, nacl.randomBytes(32)), null);
  const bad = s.slice(); bad[bad.length - 1] ^= 1; assert.equal(unseal(bad, k), null);
});
test('the message payload: caption and files, anything else is an ordinary message', () => {
  const p = parseMedia(packMedia('hi', [f]))!; assert.equal(p.text, 'hi'); assert.equal(p.files[0].url, f.url);
  assert.equal(parseMedia('hello'), null); assert.equal(parseMedia(packMedia('x', [])), null);
  assert.equal(parseMedia(packMedia('x', [{ ...f, url: 'https://evil.example/x' }])), null);
  assert.equal(parseMedia(packMedia('x', [{ ...f, mime: 'text/html' }])), null);
});
test('JPEG: EXIF/GPS (APP1) and IPTC (APP13) go, the picture stays', () => {
  const seg = (m: number, body: number[]) => [0xff, m, 0, body.length + 2, ...body];
  const jpg = new Uint8Array([0xff, 0xd8, ...seg(0xe0, [1, 2]), ...seg(0xe1, [0x45, 0x78, 0x69, 0x66, 9, 9]), ...seg(0xed, [7]), ...seg(0xdb, [3]), 0xff, 0xda, 0, 2, 5, 6, 0xff, 0xd9]);
  const out = [...cleanMeta(jpg, 'image/jpeg')];
  assert.deepEqual(out, [0xff, 0xd8, ...seg(0xe0, [1, 2]), ...seg(0xdb, [3]), 0xff, 0xda, 0, 2, 5, 6, 0xff, 0xd9]);
});
test('PNG: text and eXIf chunks go', () => {
  const chunk = (t: string, body: number[]) => [0, 0, 0, body.length, ...[...t].map(c => c.charCodeAt(0)), ...body, 1, 2, 3, 4];
  const head = [0x89, 0x50, 0x4e, 0x47, 0x0d, 0x0a, 0x1a, 0x0a];
  const png = new Uint8Array([...head, ...chunk('IHDR', [1]), ...chunk('tEXt', [65, 66]), ...chunk('eXIf', [9]), ...chunk('IDAT', [7]), ...chunk('IEND', [])]);
  assert.deepEqual([...cleanMeta(png, 'image/png')], [...head, ...chunk('IHDR', [1]), ...chunk('IDAT', [7]), ...chunk('IEND', [])]);
});
test('MP4: the place atom is blanked, the size of everything unchanged', () => {
  const xyz = [0, 0, 0, 16, 0xa9, 0x78, 0x79, 0x7a, ...[...'+12.9+77.5/'].slice(0, 8).map(c => c.charCodeAt(0))];
  const mp4 = new Uint8Array([0, 0, 0, 8, 0x66, 0x74, 0x79, 0x70, ...xyz, 1, 2]); const out = cleanMeta(mp4, 'video/mp4');
  assert.equal(out.length, mp4.length); assert.deepEqual([...out.subarray(16, 24)], [0, 0, 0, 0, 0, 0, 0, 0]); assert.deepEqual([...out.subarray(0, 16)], [...mp4.subarray(0, 16)]);
});

test('an encrypted photo keeps how it is turned, and nothing else of its EXIF', () => {
  for (const le of [true, false]) {
    const two = (v: number) => (le ? [v & 255, v >> 8] : [v >> 8, v & 255]); const four = (v: number) => (le ? [...two(v), 0, 0] : [0, 0, ...two(v)]);
    const tiff = [...(le ? [0x49, 0x49] : [0x4d, 0x4d]), ...two(42), ...four(8), ...two(2), ...two(0x0110), ...two(2), ...four(4), 71, 80, 83, 0, ...two(0x0112), ...two(3), ...four(1), ...two(6), 0, 0, ...four(0)];
    const body = [0x45, 0x78, 0x69, 0x66, 0, 0, ...tiff]; const jpg = new Uint8Array([0xff, 0xd8, 0xff, 0xe1, 0, body.length + 2, ...body, 0xff, 0xda, 0, 2, 9, 9, 0xff, 0xd9]);
    const out = [...cleanMeta(jpg, 'image/jpeg')]; const at = out.length - 8;
    assert.deepEqual(out.slice(0, 6), [0xff, 0xd8, 0xff, 0xe1, 0, 34]); assert.equal(out[2 + 2 + 2 + 6 + 8 + 2 + 9], 6); assert.equal(2 + 2 + 34, at);
    assert.ok(!Buffer.from(out).includes('GPS')); assert.deepEqual([...cleanMeta(new Uint8Array(out), 'image/jpeg')], out, 'a clean one stays as it is');
  }
});
test('voice notes and papers travel sealed; web pages, programs and photos that keep their place do not', () => {
  for (const mime of ['audio/m4a', 'application/pdf', 'text/plain']) { assert.ok(maySeal(mime)); assert.equal(parseMedia(packMedia('', [{ ...f, mime, name: 'n', dur: 3 }]))!.files[0].mime, mime); }
  for (const mime of ['text/html', 'application/vnd.android.package-archive', 'application/zip', 'image/heic', 'image/svg+xml']) assert.equal(maySeal(mime), false, mime);
  assert.equal(parseMedia(packMedia('', [{ ...f, mime: 'application/zip' }])), null);
});
