// R71 area 12 (vibeloop2 e2fc1708): Studio offers noise clean-up and even volume only while features.mediaHelpers === true; they ride in the video edit.
import { test } from 'node:test'; import assert from 'node:assert/strict'; import { readFileSync } from 'node:fs';
import { untr } from './untr';
import * as __fs from 'node:fs';
const __RFS = (path: Parameters<typeof __fs.readFileSync>[0], _enc?: unknown) => untr(String(__fs.readFileSync(path, 'utf8')));   // English text whether or not extract-strings ran
test('Studio: switch exactly true; fields are denoise and loudness off|auto', () => {
  const s = __RFS(new URL('../src/screens/Studio.tsx', import.meta.url), 'utf8');
  assert.match(s, /features\.mediaHelpers === true/); assert.match(s, /mediaHelpersOn \? <>/); assert.match(s, /denoise: !v\.denoise/); assert.match(s, /loudness: v\.loudness === 'auto' \? 'off' : 'auto'/);
  assert.match(__RFS(new URL('../src/components/VideoClip.tsx', import.meta.url), 'utf8'), /denoise\?: boolean; loudness\?: 'off' \| 'auto'/);
});
