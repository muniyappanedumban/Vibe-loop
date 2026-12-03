import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { anyAlt, editedMedia, newMedia } from '../src/lib/imageAlt.ts';
const pic = (uri: string, kind = 'image') => ({ file: { uri, kind } });
test('a new post says a description only where there is one, and never for a video', () => {
  assert.deepEqual(newMedia(['/a', '/b', '/c'], [pic('a'), pic('b'), pic('c', 'video')], { a: ' A kite ', c: 'x' }), [{ url: '/a', alt: 'A kite' }, { url: '/b' }, { url: '/c' }]);
  assert.equal(anyAlt([pic('a')], { a: '  ' }), false);
});
test('a replaced photo does not get the old description', () => assert.deepEqual(newMedia(['/new'], [pic('new')], { old: 'A kite' }), [{ url: '/new' }]));
test('editing can take a description away; with the switch off nothing is sent', () => {
  assert.deepEqual(editedMedia(['/a'], [pic('a')], { a: '' }, true), [{ url: '/a', alt: '' }]); assert.deepEqual(editedMedia(['/a'], [pic('a')], { a: 'x' }, false), [{ url: '/a' }]);
});
test('strict switch, and both screens use it', () => {
  assert.match(readFileSync('src/components/AltTexts.tsx', 'utf8'), /imageAlt === true/);
  assert.match(readFileSync('src/screens/Studio.tsx', 'utf8'), /newMedia\(urls, tray\.current\(\), alts\)/); assert.match(readFileSync('src/screens/PostMedia.tsx', 'utf8'), /editedMedia\(urls, tray\.current\(\), alts, altOn\)/);
});
