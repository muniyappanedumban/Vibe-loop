import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync, readdirSync } from 'node:fs';
import { untr } from './untr';
import * as __fs from 'node:fs';
const __RFS = (path: Parameters<typeof __fs.readFileSync>[0], _enc?: unknown) => untr(String(__fs.readFileSync(path, 'utf8')));   // English text whether or not extract-strings ran
const at = (p: string) => __RFS(new URL('../src/' + p, import.meta.url), 'utf8'); const files = (readdirSync(new URL('../src', import.meta.url), { recursive: true }) as string[]).filter(f => /\.tsx?$/.test(f));
test('pages over the page ask the phone’s Reduce Motion', () => { assert.deepEqual(files.filter(f => f !== 'lib/motion.tsx' && /<Modal\b/.test(at(f))), []); assert.ok(files.filter(f => /<MoModal\b/.test(at(f))).length >= 10); assert.match(at('lib/motion.tsx'), /animationType=\{rm \? 'none' :/); });
test('every file that starts an animation asks', () => assert.deepEqual(files.filter(f => /Animated\.(timing|spring|loop|decay)\(/.test(at(f)) && !/use(ReduceMotion|Motion|StillFor)\(|reduceMotion\(/.test(at(f))), []));
test('no screen scrolls by itself without asking', () => assert.deepEqual(files.filter(f => /animated: true/.test(at(f))), []));
