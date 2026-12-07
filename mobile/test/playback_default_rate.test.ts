// Owner bug (5 Dec, reported 7 Dec): videos played at 0.5x. Normal viewing is 1x. A speed other than 1 may come only from the
// creator's own edit (edit.speed) or from a viewer's chip. The three playback sites must default to 1 and the chip must start at 1.
import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { startSpeed, readPreset } from '../src/lib/editorPreset.ts';

const src = (p: string) => readFileSync(new URL(`../src/${p}`, import.meta.url), 'utf8');

test('a new video clip starts at 1x unless a template asked for another speed', () => {
  assert.equal(startSpeed({}, 'video'), 1);
  assert.equal(startSpeed({ speed: undefined }, 'video'), 1);
  assert.equal(startSpeed({ speed: 0.5 }, 'image'), 1, 'a photo never gets a speed');
});

test('a template preset can set a speed only from the allowed list', () => {
  assert.deepEqual(readPreset({ speed: 0.5 }, []), { speed: 0.5 });
  assert.deepEqual(readPreset({ speed: 0.3 }, []), {}, 'out-of-range speed is dropped');
  assert.deepEqual(readPreset({}, []), {}, 'no preset means no speed');
});

test('the viewer chip starts at 1x and playback defaults to 1 at every site', () => {
  assert.match(src('components/FlickParts.tsx'), /useState<number \| null>\(null\)/);   // the viewer's pick starts empty: the post's own speed plays (vl6-flickspeed)
  assert.match(src('components/VideoClip.tsx'), /speed: 1, \.\.\.\(edit \?\? \{\}\)/);
  assert.match(src('components/VideoClip.tsx'), /playbackRate = e\.speed \|\| 1/);
  assert.match(src('chat/media.tsx'), /playbackRate = edit\?\.speed \|\| 1/);
});
