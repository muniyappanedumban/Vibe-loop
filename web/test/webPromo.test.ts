import { test } from 'node:test'; import assert from 'node:assert/strict'; import { promoOf } from '../src/webPromoItem.ts';
test('an answer without a title or label draws nothing; only https links and known pictures are kept', () => {
  assert.equal(promoOf(null, 'x'), null); assert.equal(promoOf({ item: null }, 'x'), null); assert.equal(promoOf({ item: { title: 'A' } }, 'x'), null);
  const p = promoOf({ item: { title: 'A', label: 'From LoopVib', media: { kind: 'image', url: '/media/a.png' }, cta: { label: 'Go', url: 'javascript:alert(1)' } } }, 'http://api')!;
  assert.equal(p.image, 'http://api/media/a.png'); assert.equal(p.cta, null);
});
