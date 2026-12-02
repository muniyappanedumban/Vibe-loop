// R123 seal designs: six kinds, distinct by SHAPE (not colour alone), Realmark tiers by colour, every glyph readable on its fill.
import { test } from 'node:test'; import assert from 'node:assert/strict';
import { sealSpec, SEAL_KINDS } from '../src/theme/sealSpec';
const lum = (h: string) => { const c = [1, 3, 5].map(i => parseInt(h.slice(i, i + 2), 16) / 255).map(v => (v <= 0.03928 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4)); return 0.2126 * c[0] + 0.7152 * c[1] + 0.0722 * c[2]; };
const ratio = (a: string, b: string) => { const [x, y] = [lum(a), lum(b)].sort((p, q) => q - p); return (x + 0.05) / (y + 0.05); };
test('six seal kinds, each its own shape', () => {
  assert.deepEqual(SEAL_KINDS, ['realmark', 'maker', 'inner_circle', 'trusted_business', 'seva', 'pro']);
  assert.equal(new Set(SEAL_KINDS.map(k => sealSpec(k)!.shape)).size, 6);
});
test('Realmark tiers differ by colour and name; unknown kinds/tiers never invent a seal', () => {
  const t = ['spark', 'flame', 'blaze', 'nova'].map(x => sealSpec('realmark', x)!); assert.equal(new Set(t.map(s => s.fill)).size, 4);
  assert.equal(t[3].label, 'Realmark Nova'); assert.equal(sealSpec('gold'), null); assert.equal(sealSpec('realmark', 'diamond')!.label, 'Realmark');
});
test('every glyph is at least 3:1 on its fill (graphics contrast)', () => {
  for (const k of SEAL_KINDS) { const s = sealSpec(k)!; assert.ok(ratio(s.glyph, s.fill) >= 3, k); }
  for (const x of ['spark', 'flame', 'blaze', 'nova']) { const s = sealSpec('realmark', x)!; assert.ok(ratio(s.glyph, s.fill) >= 3, x); }
});
