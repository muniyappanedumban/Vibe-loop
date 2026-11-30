import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync, readdirSync } from 'node:fs';
const at = (p: string) => readFileSync(new URL('../src/' + p, import.meta.url), 'utf8'); const files = (readdirSync(new URL('../src', import.meta.url), { recursive: true }) as string[]).filter(f => /\.tsx?$/.test(f));
test('pages over the page ask the phone’s Reduce Motion', () => { assert.deepEqual(files.filter(f => f !== 'lib/motion.tsx' && /<Modal\b/.test(at(f))), []); assert.ok(files.filter(f => /<MoModal\b/.test(at(f))).length >= 10); assert.match(at('lib/motion.tsx'), /animationType=\{rm \? 'none' :/); });
test('every file that starts an animation asks', () => assert.deepEqual(files.filter(f => /Animated\.(timing|spring|loop|decay)\(/.test(at(f)) && !/use(ReduceMotion|Motion)\(|reduceMotion\(/.test(at(f))), []));
test('no screen scrolls by itself without asking', () => assert.deepEqual(files.filter(f => /animated: true/.test(at(f))), []));
