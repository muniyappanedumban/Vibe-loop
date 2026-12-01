// R90 / §5: post menu saves media with the label, or without it (a separate unlock: 402). OFF unless features.mediaDownloads === true.
import { test } from 'node:test'; import assert from 'node:assert/strict'; import { readFileSync } from 'node:fs';
import { untr } from './untr';
import * as __fs from 'node:fs';
const __RFS = (path: Parameters<typeof __fs.readFileSync>[0], _enc?: unknown) => untr(String(__fs.readFileSync(path, 'utf8')));   // English text whether or not extract-strings ran
test('download with/without label', () => {
  const s = __RFS(new URL('../src/screens/Social.tsx', import.meta.url), 'utf8'); assert.match(s, /features\.mediaDownloads === true/); assert.match(s, /download\?item=0&quality=standard&clean=\$\{clean \? 1 : 0\}/); assert.match(s, /e\?\.status === 402 \? 'Saving without the VibeLoop label is a separate unlock/);
});
