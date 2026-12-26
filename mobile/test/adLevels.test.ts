import { test } from 'node:test'; import assert from 'node:assert/strict';
import { aim, groupsProblem, lookCreative, lookProblem, nextGroup, putAd, share } from '../src/lib/adLevels.ts';
test('ad groups: a name each, one group per ad, hours in words', () => {
  const a = nextGroup([]), b = nextGroup([a]); assert.equal(b.name, 'Ad group 2'); assert.equal(groupsProblem([a, b], 1000), null);
  assert.match(groupsProblem([a, { ...b, name: 'ad group 1' }], 1000)!, /Two ad groups/); assert.match(groupsProblem([{ ...a, dayCap: 2000 }], 1000)!, /more than/);
  assert.match(groupsProblem([aim(a, { hours: { from: '5', to: '21:00' } })], 1000)!, /17:00/);
  const l = putAd(putAd([a, b], 0, 'x', true), 1, 'x', true); assert.deepEqual(l.map(g => g.creatives), [[], ['x']]); assert.deepEqual(aim(aim(a, { langs: ['ta'] }), { langs: [] }).targeting, {}); });
test('a look says what is missing, and is sent as the server wants it', () => {
  assert.equal(lookProblem('image', ['image'], ['feed'], 'A', ''), null); assert.match(lookProblem('image', ['video'], ['feed'], 'A', '')!, /photo/); assert.match(lookProblem('blink', ['image'], ['feed'], 'A', '')!, /stories/);
  assert.match(lookProblem('carousel', ['image'], ['feed'], 'A', '')!, /2 to 10/); assert.match(lookProblem('text', [], ['feed'], 'A', 'short')!, /sentence/); assert.match(lookProblem('banner_ad', ['image'], ['feed'], 'x'.repeat(41), '')!, /short/);
  const c = lookCreative('carousel', { title: ' Dosa ', body: '', cta: 'shop now', url: 'https://a.in' }, ['/media/m1', 'https://x.in/media/m2?s=1']); assert.deepEqual(c.media, [{ mediaId: 'm1' }, { mediaId: 'm2' }]); assert.equal(c.cta, 'Shop now'); assert.equal(c.title, 'Dosa');
  const pro = { title: 'a', body: '', cta: 'View profile', url: '' }; assert.equal(lookCreative('image', pro, [], ['View profile']).cta, 'View profile'); assert.equal(lookCreative('image', pro, []).cta, 'Learn more'); assert.equal(lookCreative('click_to_chat', pro, [], ['View profile']).cta, 'Message us');
  assert.ok(!('url' in lookCreative('click_to_chat', { title: 'a', body: '', cta: 'x', url: 'https://a.in' }, []))); });
test('bars are against the longest', () => { assert.equal(share(5, [10, 5, null]), 50); assert.equal(share(null, [1]), 0); });
