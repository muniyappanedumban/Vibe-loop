// R187 section 21: the Blink viewer's Save (own Blink, behind mediaDownloads AND storiesDownloads) and Repost (behind blinkReposts),
// both asking the server; a repost credits the original; the author can stop reposts of their Blinks.
import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
const src = (p: string) => readFileSync(new URL(`../${p}`, import.meta.url), 'utf8');
const a = src('src/chat/BlinkActions.tsx');

test('Save uses the own-Blink download, only for the author and only with both download switches on', () => {
  assert.match(a, /call<\{ url: string \}>\('GET', `\/sparks\/\$\{id\}\/download`\)/);
  assert.match(a, /useSwitch\('mediaDownloads'\), stories = useSwitch\('storiesDownloads'\)/);
  assert.match(a, /const showSave = mine && dlOn/);
});

test('Repost asks the server first and only shows for someone else\'s Blink with the switch on', () => {
  assert.match(a, /`\/sparks\/\$\{id\}\/repost-info`/);
  assert.match(a, /showRepost = !mine && repostOn && can/);
  assert.match(a, /useSwitch\('blinkReposts'\)/);
});

test('a repost credits the original, and the author can stop reposts of their Blinks', () => {
  assert.match(a, /`\/sparks\/\$\{id\}\/repost-of`/);
  assert.match(a, /Reposted from \{who\}/);
  assert.match(a, /call<\{ allow: boolean \}>\('PUT', '\/me\/blink-reposts'/);
});

test('the Blink viewer shows the actions even when viewers are off', () => {
  const p = src('src/chat/screens/Parity.tsx');
  assert.match(p, /if \(!on \|\| !online\(\)\) return <View[^\n]*<BlinkActions id=\{id\} mine=\{mine\} \/>/);
});

test('a repost Blink draws its ORIGINAL (server card) only with blinkReposts on; otherwise today exactly', () => {
  const s = src('src/screens/Social.tsx');
  assert.match(s, /const repostOn = useSwitch\('blinkReposts'\)/);
  assert.match(s, /const rp: any = sp && repostOn && !sp\.mediaUrl \? \(sp as any\)\.repost : null;/);
  assert.match(s, /const shown: any = looking \? \{ \.\.\.sp, mediaUrl: opened!\.mediaUrl \} : rp \? \{ \.\.\.sp, mediaUrl: rp\.mediaUrl, hue: rp\.hue, lens: rp\.lens, place: rp\.place, layers: rp\.layers \} : sp;/);
  assert.match(s, /isAudioUrl\(shown\.mediaUrl\)/);
  assert.match(s, /<CanvasText stickers=\{shown\.layers\}/);
});
