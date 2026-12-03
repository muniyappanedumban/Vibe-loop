import { test } from 'node:test';
import assert from 'node:assert/strict';
import { adCards, cardAt } from '../src/lib/adCards';

const img = (n: number, x = {}) => ({ url: `/media/${n}.jpg`, kind: 'image', ...x });
test('a carousel ad shows every card in order, with its own line and page', () => {
  const r = adCards({ url: 'https://shop.example', creative: { format: 'carousel', media: [img(1, { headline: ' Red ', link: 'https://shop.example/red' }), { url: '/media/2.mp4', kind: 'video' }, img(3, { link: 'javascript:x' })] } })!;
  assert.deepEqual(r.map(c => [c.url, c.video, c.title, c.link]), [['/media/1.jpg', false, 'Red', 'https://shop.example/red'], ['/media/2.mp4', true, '', 'https://shop.example'], ['/media/3.jpg', false, '', 'https://shop.example']]);
});
test('other ads, and a carousel with one card left, look as before', () => {
  assert.equal(adCards({ creative: { format: 'image', media: [img(1), img(2)] } }), null);
  assert.equal(adCards({ creative: { format: 'carousel', media: [img(1)] } }), null);
  assert.equal(adCards(null), null);
  assert.equal(adCards({ creative: { format: 'carousel', media: [img(1), img(2)] } })![0].link, null);
});
test('the card in front follows the swipe, in both directions of writing', () => {
  assert.equal(cardAt(0, 258, 3), 0); assert.equal(cardAt(250, 258, 3), 1); assert.equal(cardAt(-516, 258, 3), 2); assert.equal(cardAt(9999, 258, 3), 2);
});
