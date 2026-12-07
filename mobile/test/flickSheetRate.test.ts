// The "Playback speed" pick in the "..." sheet is for the Flick on screen only: a new Flick starts at 1x.
// Owner bug (7 Dec): videos stayed at 0.5x. The sheet's rate lived in a global store and was never reset.
import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';

const src = readFileSync(new URL('../src/components/FlickParts.tsx', import.meta.url), 'utf8');

test('a new Flick resets the sheet speed to 1x, next to the viewer chip', () => {
  assert.match(src, /useEffect\(\(\) => \{ setRate\(1\);[^}]*useFlickRate\.getState\(\)\.set\(1\);[^}]*\}, \[uri\]\)/);
});

test('the sheet store starts at 1x', () => {
  const f = readFileSync(new URL('../src/components/FlickMore.tsx', import.meta.url), 'utf8');
  assert.match(f, /export const useFlickRate = create<[^\n]*>\(set => \(\{ rate: 1,/);
});
