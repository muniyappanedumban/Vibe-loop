// Owner 21 Dec (vl2 on build 2113): the full-screen Videos player must always show its labelled speaker button.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';

test('speaker shown in the clean picture, only the bar hides', () => {
  const clip = readFileSync(new URL('../src/components/VideoClip.tsx', import.meta.url), 'utf8');
  assert.doesNotMatch(clip, /flick\?\.clean \? null : <SideVolume/);
  assert.match(clip, /<SideVolume [^>]*bar=\{barOn && !flick\?\.clean\}/);
  const side = readFileSync(new URL('../src/components/ClipControls.tsx', import.meta.url), 'utf8');
  assert.match(side, /accessibilityLabel=\{muted \? 'Turn sound on' : 'Turn sound off'\}/);
});
