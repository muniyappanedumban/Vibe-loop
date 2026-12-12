// R187 (vibeloop9's read): the intensity chips show only for lenses the saved photo applies at a strength (a tint `t` or a wash `g`),
// so the export always matches the preview. Special lenses (frames, renderers) have no chips.
import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
const src = (p: string) => readFileSync(new URL(`../src/${p}`, import.meta.url), 'utf8');

test('the intensity row is gated on a simple lens (t or g)', () => {
  assert.match(src('components/MediaEditor.tsx'), /LENSES\.some\(x => x\.key === e\.filter\.split\('@'\)\[0\] && \(x\.t \|\| x\.g\)\)/);
});
