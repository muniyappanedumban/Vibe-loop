import { test } from 'node:test'; import assert from 'node:assert/strict'; import { readFileSync } from 'node:fs';
// M22 albums (features.chatAlbums, OFF): grouping is by the album id the server stamps; the grid replaces the run.
const src = readFileSync(new URL('../src/chat/screens/Chats.tsx', import.meta.url), 'utf8');
import { inAlbumAfterFirst, albumRun } from '../src/chat/albums';
const a = (id: string, al?: string) => ({ id, ref: al ? { type: 'album', id: al } : null });
test('a run of one album folds into its first message', () => {
  const list = [a('x'), a('p1', 'A'), a('p2', 'A'), a('p3', 'A'), a('q1', 'B'), a('q2', 'B'), a('y')];
  assert.deepEqual(list.map((_, i) => inAlbumAfterFirst(list, i)), [false, false, true, true, false, true, false]);
  assert.deepEqual(albumRun(list, 1).map((m: any) => m.id), ['p1', 'p2', 'p3']);
  assert.deepEqual(albumRun(list, 4).map((m: any) => m.id), ['q1', 'q2']);
});
test('switch-gated, and only photos/videos go as an album', () => {
  assert.match(src, /features as any\)\?\.chatAlbums === true/);
  assert.match(src, /albumsOn && list\.length >= 2 && list\.every\(f => \/\^\(image\|video\)/);
  assert.match(readFileSync(new URL('../src/chat/useChat.ts', import.meta.url), 'utf8'), /meta\.album \? \{ album: true \}/);
});
