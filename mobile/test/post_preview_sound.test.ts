// Owner bug 19 Dec: a video added to a post had no sound in the preview and while editing it. The preview was muted whenever
// simple LoopVib was OFF (its default), because the mute read `!simple || !hear || busy`. Sound now follows only "Play the sound here" and a busy upload.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';

test('the new-post video preview is not muted by simple mode', () => {
  const src = readFileSync(new URL('../src/screens/Studio.tsx', import.meta.url), 'utf8');
  const mutes = [...src.matchAll(/<VideoClip [^>]*?muted=\{([^}]*)\}/g)].map(m => m[1]);
  assert.ok(mutes.length >= 2, 'both previews found');
  for (const m of mutes) { assert.ok(!/simple/.test(m), `preview mute depends on simple mode: ${m}`); assert.ok(/hear/.test(m)); }
});
