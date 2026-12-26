// Curated 044: helpers without a catalogue key follow the same setting as the keyed places.
import { test } from 'node:test'; import assert from 'node:assert/strict'; import { readFileSync, readdirSync } from 'node:fs';
import { allStill, NO_PICKS } from '../src/lib/motionRules';
import { untr } from './untr';
import * as __fs from 'node:fs';
const __RFS = (path: Parameters<typeof __fs.readFileSync>[0], _enc?: unknown) => untr(String(__fs.readFileSync(path, 'utf8')));   // English text whether or not extract-strings ran
const mine = { motion: { userControl: { social: true, chat: true } } };
test('nothing set: only the phone counts, as before', () => { assert.equal(allStill({}, 'social', NO_PICKS, false), false); assert.equal(allStill({}, 'chat', { social: 'off', chat: 'off' }, false), false); assert.equal(allStill({}, 'social', NO_PICKS, true), true); });
test('a person\'s choice stops them, for that side only; so do the admin\'s reduced and app-wide switches', () => {
  for (const p of ['off', 'reduced'] as const) { assert.equal(allStill(mine, 'social', { social: p, chat: 'on' }, false), true); assert.equal(allStill(mine, 'chat', { social: p, chat: 'on' }, false), false); }
  assert.equal(allStill({ motion: { reduced: { chat: true } } }, 'chat', NO_PICKS, false), true); assert.equal(allStill({ motion: { master: false } }, 'social', NO_PICKS, false), true);
});
test('every file that animates asks a shared switch', () => {
  const root = new URL('../src/', import.meta.url); const bad: string[] = [];
  for (const f of readdirSync(root, { recursive: true }) as string[]) if (f.endsWith('.tsx')) { const s = __RFS(new URL(f, root), 'utf8');
    if (/Animated\.(timing|spring|loop)\(/.test(s) && !/useReduceMotion\(|useMotion\(|useStillFor\(|useEngineRun\(|reduceMotion\(/.test(s)) bad.push(f); }
  assert.deepEqual(bad, []);
  assert.match(__RFS(new URL('lib/motion.tsx', root), 'utf8'), /return useConfig\(s => allStill\(s\.cfg, side, picks, phone\)\)/);
});
