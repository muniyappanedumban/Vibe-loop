import test from 'node:test'; import assert from 'node:assert/strict'; import { deflateRawSync } from 'node:zlib'; import { randomBytes } from 'node:crypto';
import { BadZip, bytesOf, entries, inflate, utf8 } from '../src/lib/unzip';
import { guessMe, parseChat, sortOf, textFile, titleOf, trueKind } from '../src/lib/waImport';

const zip = (files: [string, Buffer, { size?: number; lock?: boolean }?][], store = false) => {
  const parts: Buffer[] = [], dir: Buffer[] = []; let at = 0;
  for (const [n, d, o] of files) { const name = Buffer.from(n), p = store ? d : deflateRawSync(d), h = Buffer.alloc(30), c = Buffer.alloc(46);
    h.writeUInt32LE(0x04034b50, 0); h.writeUInt16LE(name.length, 26); c.writeUInt32LE(0x02014b50, 0); c.writeUInt16LE(o?.lock ? 1 : 0, 8); c.writeUInt16LE(store ? 0 : 8, 10);
    c.writeUInt32LE(p.length, 20); c.writeUInt32LE(o?.size ?? d.length, 24); c.writeUInt16LE(name.length, 28); c.writeUInt32LE(at, 42); parts.push(h, name, p); dir.push(c, name); at += 30 + name.length + p.length; }
  const d = Buffer.concat(dir), e = Buffer.alloc(22); e.writeUInt32LE(0x06054b50, 0); e.writeUInt16LE(files.length, 10); e.writeUInt32LE(d.length, 12); e.writeUInt32LE(at, 16); const all = new Uint8Array(Buffer.concat([...parts, d, e]));
  return { size: all.length, read: async (a: number, n: number) => all.slice(a, a + n) };
};

test('zip: reads packed and plain files, and the words come back whole', async () => {
  const big = Buffer.from('வணக்கம் Amma 😀 '.repeat(5000)), rnd = randomBytes(90_000);
  for (const store of [false, true]) { const z = zip([['_chat.txt', big], ['a.jpg', rnd]], store), e = await entries(z); assert.deepEqual(e.map(x => x.name), ['_chat.txt', 'a.jpg']);
    assert.equal(utf8(await bytesOf(z, e[0], 1e6)), big.toString()); assert.deepEqual(Buffer.from(await bytesOf(z, e[1], 1e6)), rnd); }
  for (const level of [1, 9]) assert.deepEqual(Buffer.from(inflate(new Uint8Array(deflateRawSync(big, { level })), big.length)), big);
  assert.deepEqual(Buffer.from(inflate(new Uint8Array(deflateRawSync(Buffer.from('hi'), { strategy: 4 })), 2)), Buffer.from('hi'));      // the fixed table
});
test('zip: nothing in it is trusted', async () => {
  const e = await entries(zip([['../../etc/evil.jpg', Buffer.from('x')], ['C:\\a\\b.jpg', Buffer.from('y')], ['locked.txt', Buffer.from('z'), { lock: true }]])); assert.deepEqual(e.map(x => x.name), ['evil.jpg', 'b.jpg']);
  const bomb = zip([['_chat.txt', Buffer.alloc(5_000_000), { size: 100 }]]), [b] = await entries(bomb); await assert.rejects(bytesOf(bomb, b, 1000), BadZip);      // says 100 bytes, is 5 MB
  const honest = zip([['_chat.txt', Buffer.alloc(5_000_000)]]), [h] = await entries(honest); await assert.rejects(bytesOf(honest, h, 1000), BadZip);
  await assert.rejects(entries({ size: 50, read: async (a, n) => new Uint8Array(n) }), BadZip);
  const good = deflateRawSync(randomBytes(400).toString('hex')); for (let i = 0; i < 300; i++) { const c = new Uint8Array(good); c[i % c.length] ^= 1 << (i % 8); try { inflate(c, 800); } catch (x) { assert.ok(x instanceof BadZip, String(x)); } }
});
test('words: Android and iPhone files, day first, many lines, attachments', () => {
  const a = parseChat('25/03/21, 9:41\u202fpm - Messages and calls are end-to-end encrypted.\n25/03/21, 9:41 pm - Amma: Did you eat?\nIdli is there\n26/03/21, 07:02 - Riya: IMG-1.jpg (file attached)\nFor you\n26/03/21, 07:03 - Riya: see 10:30: ok');
  assert.equal(a.msgs.length, 4); assert.deepEqual(a.people, ['Amma', 'Riya']); assert.equal(a.msgs[0].by, ''); assert.equal(a.msgs[1].text, 'Did you eat?\nIdli is there');
  assert.equal(new Date(a.first).toISOString(), new Date(2021, 2, 25, 21, 41).toISOString()); assert.deepEqual([a.msgs[2].file, a.msgs[2].text], ['IMG-1.jpg', 'For you']); assert.equal(a.msgs[3].text, 'see 10:30: ok');
  const i = parseChat('\ufeff[04/03/2021, 12:05:09 AM] Amma: \u200e<attached: 0001-PHOTO.jpg>\r\n[04/03/2021, 12:05:10 PM] Riya Kapoor: hi'); assert.equal(i.msgs[0].file, '0001-PHOTO.jpg');
  assert.deepEqual([new Date(i.first).getHours(), new Date(i.last).getHours(), new Date(i.first).getMonth()], [0, 12, 2]);
  assert.equal(new Date(parseChat('3/25/21, 9:41 PM - A: x').first).getMonth(), 2); assert.equal(parseChat('just a note').msgs.length, 0); assert.equal(parseChat('31/02/21, 9:41 - A: x').msgs.length, 0);
});
test('names and kinds', () => {
  assert.equal(titleOf('WhatsApp Chat with Amma.txt'), 'Amma'); assert.equal(titleOf('WhatsApp Chat - Amma (2).zip'), 'Amma'); assert.equal(titleOf('notes.txt'), '');
  assert.equal(guessMe(['Riya', 'Amma'], 'Amma'), 'Riya'); assert.equal(guessMe(['Riya', 'Amma', 'Appa'], 'Family'), null); assert.equal(textFile(['a.jpg', '_chat.txt', 'b.txt']), '_chat.txt'); assert.equal(textFile(['a.txt', 'b.txt']), null);
  assert.equal(sortOf('PTT-1.opus'), 'voice'); assert.equal(sortOf('x.html'), null);
  assert.ok(trueKind('a.jpg', Uint8Array.from([0xff, 0xd8, 0xff, ...Array(12).fill(0)]))); assert.ok(!trueKind('a.jpg', new TextEncoder().encode('<html><script>alert')));
});
