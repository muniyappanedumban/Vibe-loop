// Owner order (7 Dec): a chat or Town video or picture opens in the app's own viewer; other files keep the "Open file?" flow.
import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { mediaKindOf } from '../src/lib/mediaFile.ts';

const src = (p: string) => readFileSync(new URL(`../${p}`, import.meta.url), 'utf8');

test('pictures and videos are recognised by type first, then by name', () => {
  assert.equal(mediaKindOf('clip.bin', 'video/mp4'), 'video');
  assert.equal(mediaKindOf('x', 'image/heic'), 'image');
  assert.equal(mediaKindOf('holiday.MOV'), 'video');
  assert.equal(mediaKindOf('photo.jpeg'), 'image');
});

test('documents and archives are not media, so they keep the file flow', () => {
  assert.equal(mediaKindOf('menu.pdf', 'application/pdf'), null);
  assert.equal(mediaKindOf('bundle.zip'), null);
  assert.equal(mediaKindOf('setup.apk', 'application/vnd.android.package-archive'), null);
  assert.equal(mediaKindOf('clip.mp4', 'application/pdf'), null, 'a known non-media type wins over the name');
  assert.equal(mediaKindOf(undefined, undefined), null);
});

test('chat document rows, Town files and the chat files tab send media to the in-app viewer', () => {
  assert.match(src('src/chat/DocFile.tsx'), /mediaKindOf\(att\.name, att\.mime\)/);
  assert.match(src('src/chat/DocFile.tsx'), /\{viewer\}/);
  assert.match(src('src/chat/TownFiles.tsx'), /mediaKindOf\(f\.name/);
  assert.match(src('src/chat/screens/ChatMedia.tsx'), /mediaKindOf\(x\.attachment\?\.name, x\.attachment\?\.mime\)/);
});
