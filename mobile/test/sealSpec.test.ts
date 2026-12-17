// R123/R132 seal designs = the owner-approved prototype (R126 screen 5): 10 seals, each its own shape; check mark >= 3:1 on its fill.
import { test } from 'node:test'; import assert from 'node:assert/strict';
import { sealSpec, SEAL_KINDS } from '../src/theme/sealSpec';
const lum = (h: string) => { const c = [1, 3, 5].map(i => parseInt(h.slice(i, i + 2), 16) / 255).map(v => (v <= 0.03928 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4)); return 0.2126 * c[0] + 0.7152 * c[1] + 0.0722 * c[2]; };
const ratio = (a: string, b: string) => { const [x, y] = [lum(a), lum(b)].sort((p, q) => q - p); return (x + 0.05) / (y + 0.05); };
test('the 10 approved seals and the teacher check, each its own shape and the prototype colour', () => {
  assert.equal(SEAL_KINDS.length, 11); assert.equal(new Set(SEAL_KINDS.map(k => sealSpec(k)!.shape)).size, 11);
  assert.deepEqual([sealSpec('realmark')!.shape, sealSpec('realmark')!.fill], ['hex', '#C8371E']); assert.equal(sealSpec('inner_circle')!.shape, 'ring');
});
test('server / older names map to the same seal; unknown kinds never invent one', () => {
  assert.equal(sealSpec('trusted')!.kind, 'trusted_business'); assert.equal(sealSpec('inner')!.kind, 'inner_circle'); assert.equal(sealSpec('gold'), null);
});
test('the check mark is at least 3:1 on every fill', () => { for (const k of SEAL_KINDS) { const s = sealSpec(k)!; if (s.shape !== 'ring') assert.ok(ratio(s.glyph, s.fill) >= 3, k); } });
