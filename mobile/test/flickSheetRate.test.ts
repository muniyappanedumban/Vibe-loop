// The "Playback speed" pick in the "..." sheet is for the Flick on screen only: a new Flick starts at 1x.
// Owner bug (7 Dec): videos stayed at 0.5x. The sheet's rate lived in a global store and was never reset.
import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';

const src = readFileSync(new URL('../src/components/FlickParts.tsx', import.meta.url), 'utf8');

test('a new Flick clears the sheet pick (follow the post), next to the viewer chip', () => {   // owner 7 Dec: the post's own speed plays until the viewer picks
  assert.match(src, /useEffect\(\(\) => \{ setPicked\(null\);[^}]*useFlickRate\.getState\(\)\.set\(null\);[^}]*\}, \[uri\]\)/);
});

test('the sheet store starts with no pick (follows the post)', () => {
  const f = readFileSync(new URL('../src/components/FlickMore.tsx', import.meta.url), 'utf8');
  assert.match(f, /export const useFlickRate = create<[^\n]*>\(set => \(\{ rate: null,/);
});
