// Owner bug (5 Dec, reported 7 Dec): videos played at 0.5x. Normal viewing is 1x. A speed other than 1 may come only from the
// creator's own edit (edit.speed) or from a viewer's chip. The three playback sites must default to 1 and the chip must start at 1.
import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { startSpeed, readPreset } from '../src/lib/editorPreset.ts';

const src = (p: string) => __RFS(new URL(`../src/${p}`, import.meta.url), 'utf8');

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

// Owner bug (12 Dec): a speed picked on one video stuck on the next, and the native fullscreen button handed playback to a
// separate system screen ("plays like an outside player"). Every player starts at 1x and every VideoView stays in the app.
import { readdirSync, statSync } from 'node:fs';
import * as PS from '../src/lib/playerState.ts';
import { untr } from './untr';
import * as __fs from 'node:fs';
const __RFS = (path: Parameters<typeof __fs.readFileSync>[0], _enc?: unknown) => untr(String(__fs.readFileSync(path, 'utf8')));   // English text whether or not extract-strings ran
test('the shared player starts at 1x and a new video or close goes back to 1x', () => {
  assert.equal(PS.initial.speed, 1);
  let s = PS.reduce(PS.initial, { t: 'load', source: { uri: '/media/a.mp4' } } as any);
  s = PS.reduce(s, { t: 'speed', to: 0.5 } as any); assert.equal(s.speed, 0.5);
  assert.equal(PS.reduce(s, { t: 'load', source: { uri: '/media/b.mp4' } } as any).speed, 1);
  assert.equal(PS.reduce(s, { t: 'close' } as any).speed, 1);
});
test('no VideoView can open the system fullscreen player, and no video is handed to another app', () => {
  const walk = (d: string): string[] => readdirSync(d).flatMap(n => { const p = `${d}/${n}`; return statSync(p).isDirectory() ? walk(p) : /\.tsx?$/.test(n) ? [p] : []; });
  const root = new URL('../src', import.meta.url).pathname;
  for (const f of walk(root)) {
    const s = __RFS(f, 'utf8');
    for (const m of s.matchAll(/<VideoView[^>]*>/g)) if (/\bnativeControls(?!=\{false\})/.test(m[0])) assert.match(m[0], /fullscreenOptions=\{\{ enable: false \}\}/, `${f}: native controls without fullscreen off`);
    assert.doesNotMatch(s, /presentFullscreenPlayer|enterFullscreen\(/, `${f}: system fullscreen`);
    assert.doesNotMatch(s, /openURL\([^)]*\.(mp4|m3u8|mov|webm)/i, `${f}: a video handed to another app`);
  }
});
