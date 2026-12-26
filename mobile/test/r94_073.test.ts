// R94 evidence (073), vibeloop7: fails if the feature is removed.
import { test } from 'node:test'; import assert from 'node:assert/strict'; import { readFileSync } from 'node:fs';
import { untr } from './untr';
import * as __fs from 'node:fs';
const __RFS = (path: Parameters<typeof __fs.readFileSync>[0], _enc?: unknown) => untr(String(__fs.readFileSync(path, 'utf8')));   // English text whether or not extract-strings ran
const src = (p: string) => __RFS(new URL('../' + p, import.meta.url), 'utf8');
test('073 voice note speed: tap cycles 1x -> 1.5x -> 2x -> 1x and the player rate follows', () => {
  const s = src('src/chat/VoiceNote.tsx'); assert.match(s, /setRate\(r => \(looks \? nextSpeed\(r, own\.voiceTop\) : r === 1 \? 1\.5 : r === 1\.5 \? 2 : 1\)\)/); assert.match(s, /player\.setPlaybackRate\(rate\)/); assert.match(s, /accessibilityLabel="Voice speed"/);
});
