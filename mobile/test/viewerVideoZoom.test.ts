// Owner item 12 Dec (viewerVideoZoom, OFF): in the media viewer a playing video can be pinch-zoomed and switched between fit and fill.
import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
const s = readFileSync(new URL('../src/components/MediaViewer.tsx', import.meta.url), 'utf8');
test('only with the switch: videos zoom, and fit/fill is offered; off: as before (photos only zoom, video fits)', () => {
  assert.match(s, /viewerVideoZoom === true/);
  assert.match(s, /it\?\.kind === 'image' \|\| \(vz && it\?\.kind === 'video'\)/);
  assert.match(s, /fill=\{vz && fill\}/); assert.match(s, /fit=\{fill \? 'cover' : 'contain'\}/);
});
test('each new video starts fitted (the whole picture, its own shape)', () => assert.match(s, /setV\(G\.HOME\); setFill\(false\)/));
