import { test } from 'node:test';
import assert from 'node:assert/strict';
import nacl from 'tweetnacl';
import { cleanMeta, packMedia, parseMedia, seal, unseal, MAGIC } from '../src/chat/sealMediaCore';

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
