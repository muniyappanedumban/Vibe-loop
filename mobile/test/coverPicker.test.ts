// R71 area 12 cover picker (vibeloop2 7637cccc): ask the server for candidates, PATCH coverUrl; OFF unless features.mediaHelpers === true.
import { test } from 'node:test'; import assert from 'node:assert/strict'; import { readFileSync } from 'node:fs';
test('EditPost cover picker', () => {
  const s = readFileSync(new URL('../src/screens/PostMedia.tsx', import.meta.url), 'utf8');
  assert.match(s, /features\.mediaHelpers === true/); assert.match(s, /'POST', `\/media\/\$\{encodeURIComponent\(mid\)\}\/thumbnails`/); assert.match(s, /\{ coverUrl: url \}/);
  const re = /\/media\/([0-9a-zA-Z_-]{6,64})\.(mp4|mov|webm|m4v)/; assert.equal((re.exec('https://x/media/abc123def.mp4') || [])[1], 'abc123def'); assert.equal(re.exec('/media/a.jpg'), null);
});
