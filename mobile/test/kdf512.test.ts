import { test } from 'node:test'; import assert from 'node:assert/strict'; import { pbkdf2Sync, randomBytes } from 'node:crypto';
import { deriveKey } from '../src/chat/kdf512.ts';
const B = (x: string) => new TextEncoder().encode(x);
const node = (p: string, s: Uint8Array, n: number) => pbkdf2Sync(p, s, n, 32, 'sha512').toString('hex');
test('the key is the standard PBKDF2-SHA512 one: short, long and Indian-language passphrases, several round counts', async () => {
  for (const p of ['chai kadai 2026 rain', 'x', 'நம்ம ஊரு சாயா கடை', 'k'.repeat(128), 'k'.repeat(129), 'k'.repeat(300)]) for (const n of [1, 2, 3, 1000, 2001]) { const s = new Uint8Array(randomBytes(16)); assert.equal(Buffer.from(await deriveKey(B(p), s, n)).toString('hex'), node(p, s, n), `${p.length} ${n}`); }
});
test('full strength, and it says how far it is', async () => {
  const parts: number[] = [], s = new Uint8Array(16).fill(7); assert.equal(Buffer.from(await deriveKey(B('chai kadai 2026'), s, 210_000, x => parts.push(x))).toString('hex'), node('chai kadai 2026', s, 210_000));
  assert.equal(parts.length, 104); assert.ok(parts.every((x, i) => x > 0 && x < 1 && (!i || x > parts[i - 1])));
});
