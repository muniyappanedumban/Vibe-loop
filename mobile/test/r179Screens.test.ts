// R179 screens: Downloads and Media Library closed unless their admin switch is exactly on; the player and downloads follow the server.
import { test } from 'node:test'; import assert from 'node:assert/strict'; import { readFileSync } from 'node:fs';
import { sectionOn } from '../src/lib/sectionSwitches.ts';
const read = (p: string) => readFileSync(new URL(p, import.meta.url), 'utf8');

test('the two screens are closed unless their switch is exactly true', () => {
  for (const [route, key] of [['Downloads', 'downloadManager'], ['MediaLibrary', 'mediaLibrary']] as const) {
    assert.equal(sectionOn(route, undefined), false, route); assert.equal(sectionOn(route, {}), false, route);
    assert.equal(sectionOn(route, { [key]: false } as any), false, route); assert.equal(sectionOn(route, { [key]: true } as any), true, route);
  }
});

test('downloads ask the server for each file (the author\'s setting), per account, removed with the account', () => {
  const src = read('../src/lib/downloads.ts');
  assert.match(src, /call<\{ url: string \}>\('GET', `\/posts\/\$\{encodeURIComponent\(pid\)\}\/download\?item=\$\{item\}`\)/);
  assert.match(src, /byAccount/); assert.match(src, /onForgetAccount\(/);
});

test('the library previews videos in the one player only while inAppPlayer is on', () => {
  const src = read('../src/screens/MediaLibrary.tsx');
  assert.match(src, /features as any\)\.inAppPlayer === true/); assert.match(src, /open\?\.kind === 'video' \|\| open\?\.kind === 'audio'\) && playerOn \? <MediaPlayer/);
  assert.match(src, /\/me\/media-library\?section=/);
});
