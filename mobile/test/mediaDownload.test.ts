// R90 / §5: post menu saves media with the label, or without it (a separate unlock: 402). OFF unless features.mediaDownloads === true.
import { test } from 'node:test'; import assert from 'node:assert/strict'; import { readFileSync } from 'node:fs';
test('download with/without label', () => {
  const s = readFileSync(new URL('../src/screens/Social.tsx', import.meta.url), 'utf8'); assert.match(s, /features\.mediaDownloads === true/); assert.match(s, /download\?item=0&quality=standard&clean=\$\{clean \? 1 : 0\}/); assert.match(s, /e\?\.status === 402 \? 'Unlock needed'/);
});
