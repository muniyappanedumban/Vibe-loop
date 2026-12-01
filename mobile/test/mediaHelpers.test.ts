// R71 area 12 (vibeloop2 e2fc1708): Studio offers noise clean-up and even volume only while features.mediaHelpers === true; they ride in the video edit.
import { test } from 'node:test'; import assert from 'node:assert/strict'; import { readFileSync } from 'node:fs';
test('Studio: switch exactly true; fields are denoise and loudness off|auto', () => {
  const s = readFileSync(new URL('../src/screens/Studio.tsx', import.meta.url), 'utf8');
  assert.match(s, /features\.mediaHelpers === true/); assert.match(s, /mediaHelpersOn \? <>/); assert.match(s, /denoise: !v\.denoise/); assert.match(s, /loudness: v\.loudness === 'auto' \? 'off' : 'auto'/);
  assert.match(readFileSync(new URL('../src/components/VideoClip.tsx', import.meta.url), 'utf8'), /denoise\?: boolean; loudness\?: 'off' \| 'auto'/);
});
