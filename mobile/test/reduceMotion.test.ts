import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync, readdirSync } from 'node:fs';
import { untr } from './untr';
import * as __fs from 'node:fs';
const __RFS = (path: Parameters<typeof __fs.readFileSync>[0], _enc?: unknown) => untr(String(__fs.readFileSync(path, 'utf8')));   // English text whether or not extract-strings ran
const at = (p: string) => __RFS(new URL('../src/' + p, import.meta.url), 'utf8'); const files = (readdirSync(new URL('../src', import.meta.url), { recursive: true }) as string[]).filter(f => /\.tsx?$/.test(f));
test('pages over the page ask the phone’s Reduce Motion', () => { assert.deepEqual(files.filter(f => f !== 'lib/motion.tsx' && /<Modal\b/.test(at(f))), []); assert.ok(files.filter(f => /<MoModal\b/.test(at(f))).length >= 10); assert.match(at('lib/motion.tsx'), /animationType=\{rm \? 'none' :/); });
test('every file that starts an animation asks', () => assert.deepEqual(files.filter(f => /Animated\.(timing|spring|loop|decay)\(/.test(at(f)) && !/use(ReduceMotion|Motion|StillFor|EngineRun)\(|reduceMotion\(/.test(at(f))), []));
test('the social engines ask through useEngineRun, and that asks', () => assert.match(at('lib/engineRun.ts'), /const less = useStillFor\([^]*const still = less \|\|/));
test('no screen scrolls by itself without asking', () => assert.deepEqual(files.filter(f => /animated: true/.test(at(f))), []));
test('the last movements that had no check of their own: at once, or not at all, with Less motion', () => {      // vibeloop8, 26 Dec: read one by one, 60 movements in the app
  const clip = at('components/VideoClip.tsx'), media = at('chat/media.tsx'), cinema = at('components/SignInCinema.tsx'), city = at('components/City3dView.tsx');
  assert.match(clip, /if \(reduceMotion\(\)\) zoom\.setValue\(1\); else Animated\.spring\(zoom/);
  assert.match(media, /if \(reduceMotion\(\)\) dy\.setValue\(0\); else Animated\.spring\(dy/); assert.match(media, /onPanResponderTerminate: back,/);
  for (const v of ['glow', 'h', 'x', 's']) assert.match(cinema, new RegExp(`if \\(reduceMotion\\(\\)\\) \\{ ${v}\\.setValue\\((0|at)\\); return; \\} Animated\\.(timing|spring)\\(${v},`), v);
  assert.match(city, /cars = moving && look\.moving && !calm;/); assert.match(city, /\{moving && !calm \? <ToggleRow/);      // no switch for cars that stand still anyway
});
