// R71 area 12 cover picker (vibeloop2 7637cccc): ask the server for candidates, PATCH coverUrl; OFF unless features.mediaHelpers === true.
import { test } from 'node:test'; import assert from 'node:assert/strict'; import { readFileSync } from 'node:fs';
import { untr } from './untr';
import * as __fs from 'node:fs';
const __RFS = (path: Parameters<typeof __fs.readFileSync>[0], _enc?: unknown) => untr(String(__fs.readFileSync(path, 'utf8')));   // English text whether or not extract-strings ran
test('EditPost cover picker', () => {
  const s = __RFS(new URL('../src/screens/PostMedia.tsx', import.meta.url), 'utf8');
  assert.match(s, /features\.mediaHelpers === true/); assert.match(s, /'POST', `\/media\/\$\{encodeURIComponent\(mid\)\}\/thumbnails`/); assert.match(s, /\{ coverUrl: url \}/);
  const re = /\/media\/([0-9a-zA-Z_-]{6,64})\.(mp4|mov|webm|m4v)/; assert.equal((re.exec('https://x/media/abc123def.mp4') || [])[1], 'abc123def'); assert.equal(re.exec('/media/a.jpg'), null);
});
