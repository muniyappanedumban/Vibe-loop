import { test } from 'node:test'; import assert from 'node:assert/strict'; import { screenKind, subsEdit, framesOf, linkOf, lookOf, placeOn } from '../src/lib/promoLook.ts';
const a = { url: '/media/a.png', kind: 'image' as const }, v = { url: 'https://x.in/v.mp4', kind: 'video' as const };
test('a new place asks only while an admin has it on; an old place asks as before', () => {
  assert.equal(placeOn(undefined, 'raji'), false); assert.equal(placeOn({ places: ['raji'] }, 'raji'), true); assert.equal(placeOn({ places: [] }, 'signin'), false); assert.equal(placeOn(undefined, 'feed'), true);
});
test('each look needs its own media, or the plain card is drawn', () => {
  assert.equal(lookOf('story', null, [a, v]).look, 'story'); assert.equal(lookOf('story', null, [a]).look, 'card'); assert.equal(lookOf('drift', v, []).look, 'tall'); assert.equal(lookOf('shorts', a, []).look, 'card');
  assert.equal(lookOf('blink', a, []).look, 'blink'); assert.equal(lookOf('banner', a, [a, v]).look, 'card'); assert.equal(framesOf({ frames: [a, { url: 'http://x', kind: 'image' }, null] }).length, 1);
});
test('the button: the page’s own link, then the promotion’s, then the store page for this phone', () => {
  const p = { android: 'https://play.example/x', ios: '', web: 'https://x.in' };
  assert.equal(linkOf({ ...a, ctaUrl: 'https://f.in' }, { url: 'https://c.in' }, p, 'android')!.to, 'https://f.in'); assert.equal(linkOf(a, { label: 'Go', url: 'https://c.in' }, p, 'android')!.to, 'https://c.in');
  assert.equal(linkOf(undefined, null, p, 'android')!.to, p.android); assert.equal(linkOf(undefined, null, p, 'ios')!.to, p.web); assert.equal(linkOf(undefined, null, undefined, 'ios'), null);
});
test('phone, tablet or computer comes from the window', () => {
  assert.equal(screenKind('android', 360, 360), 'phone'); assert.equal(screenKind('ios', 768, 1024), 'tablet'); assert.equal(screenKind('web', 800, 1280), 'desktop'); assert.equal(screenKind('web', 390, 390), 'phone');
});
test('subtitles become timed captions: each until the next, six seconds at most; none means none', () => {
  assert.equal(subsEdit(undefined), undefined); assert.equal(subsEdit([{ at: 'x', text: 'a' }]), undefined);
  assert.deepEqual(subsEdit([{ at: 1, text: 'One' }, { at: 3, text: 'Two' }])!.captions.map(c => [c.text, c.at, c.until]), [['One', 1, 3], ['Two', 3, 9]]);
});
