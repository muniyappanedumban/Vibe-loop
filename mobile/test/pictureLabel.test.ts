import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { pictureLabel } from '../src/lib/pictureLabel.ts';
const img = { kind: 'image' }, vid = { kind: 'video' };
test('says what it is and whose it is', () => {
  assert.equal(pictureLabel({ by: 'u1', kind: 'photo' }, 'Asha'), 'Photo by Asha'); assert.equal(pictureLabel({ by: 'me', kind: 'photo' }, 'You'), 'Photo by you');
  assert.equal(pictureLabel({ by: 'u1', kind: 'photo', mediaKind: 'video' }, 'Asha'), 'Video by Asha'); assert.equal(pictureLabel({ by: 'u1', kind: 'photo' }, ''), 'Photo');
  assert.equal(pictureLabel({ by: 'u1', kind: 'carousel', media: [img, img, img] }, 'Asha'), '3 photos by Asha'); assert.equal(pictureLabel({ by: 'u1', kind: 'carousel', media: [img, vid] }, 'Asha'), '2 photos and videos by Asha');
});
test("the author's description and the words on the picture are said", () => {
  assert.equal(pictureLabel({ by: 'u1', kind: 'photo', media: [{ kind: 'image', alt: ' A red kite ' }] }, 'Asha'), 'Photo by Asha. A red kite');
  assert.equal(pictureLabel({ by: 'u1', kind: 'carousel', media: [img, { kind: 'image', alt: 'A dog' }] }, 'Asha'), '2 photos by Asha. 2: A dog');
  assert.equal(pictureLabel({ by: 'u1', kind: 'photo', canvas: { stickers: [{ kind: 'text', value: 'Happy Pongal' }, { kind: 'art', value: 'sun' }], caption: { text: 'Home' } } }, 'Asha'), 'Photo by Asha. Words on it: Happy Pongal, Home');
});
test('words the card does not draw are not said', () => {
  const t = { kind: 'text', value: 'Hidden' };
  assert.equal(pictureLabel({ by: 'u1', kind: 'photo', canvas: { stickers: [{ ...t, tag: 'place' }, { ...t, photo: 1 }] } }, 'Asha'), 'Photo by Asha');
  assert.equal(pictureLabel({ by: 'u1', kind: 'carousel', media: [img, img], canvas: { stickers: [t] } }, 'Asha'), '2 photos by Asha');
  assert.equal(pictureLabel({ by: 'u1', kind: 'photo', mediaKind: 'video', canvas: { stickers: [t] } }, 'Asha'), 'Video by Asha');
  assert.match(pictureLabel({ by: 'u1', kind: 'motion', mediaKind: 'image', canvas: { stickers: [t] } }, 'Asha'), /Words on it: Hidden/);   // a moving picture does draw them
});
test('the post card uses it', () => assert.match(readFileSync('src/screens/Social.tsx', 'utf8'), /accessibilityLabel=\{pictureLabel\(p as any, c\.name\)\} accessibilityHint=\{inDetail/));
