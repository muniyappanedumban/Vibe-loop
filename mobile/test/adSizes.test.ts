import { test } from 'node:test'; import assert from 'node:assert/strict';
import { adGaps, adLook } from '../src/ads/adSizesModel';

test('the campaign ad: its own words and picture, else its first part that was not turned down', () => {
  const own = adLook({ name: 'Chai', creative: { title: 'Fresh chai', mediaUrl: '/media/a.jpg', url: 'https://x.in', cta: 'Order' } });
  assert.deepEqual([own.brand, own.title, own.picture, own.url, own.cta], ['Chai', 'Fresh chai', '/media/a.jpg', 'https://x.in', 'Order']); assert.deepEqual(adGaps(own), []);
  const part = adLook({ name: 'Chai', creative: {} }, [{ format: 'image', status: 'rejected', title: 'no' }, { format: 'image', title: 'Hot', media: [{ kind: 'video', url: '/v.mp4' }, { url: '/p.jpg', view: '/p_v.jpg' }] }]);
  assert.equal(part.title, 'Hot'); assert.equal(part.picture, '/p_v.jpg'); assert.deepEqual(adGaps(part), ['link']);
});
test('what is missing: picture, headline, link; a chat ad needs no link; a sponsored post nothing', () => {
  assert.deepEqual(adGaps(adLook({ name: 'x', creative: {} })), ['picture', 'headline', 'link']);
  assert.deepEqual(adGaps(adLook({ name: 'x', creative: {} }, [{ format: 'click_to_chat', title: 'Ask us', media: [{ url: '/a.jpg' }] }])), []);
  assert.deepEqual(adGaps(adLook({ name: 'x', type: 'sponsored_post', creative: {} })), []);
});
