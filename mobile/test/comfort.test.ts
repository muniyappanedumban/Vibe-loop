// Curated #048 plain mode and #049 vibration: admin switch AND the person's own choice; OFF otherwise.
import { test } from 'node:test'; import assert from 'node:assert/strict'; import { readFileSync } from 'node:fs';
import { buzzMs, buzzOffered, cleanComfort, plainOn } from '../src/lib/comfortRule.ts';
import { untr } from './untr';
import * as __fs from 'node:fs';
const __RFS = (path: Parameters<typeof __fs.readFileSync>[0], _enc?: unknown) => untr(String(__fs.readFileSync(path, 'utf8')));   // English text whether or not extract-strings ran
const src = (p: string) => __RFS(new URL('../' + p, import.meta.url), 'utf8');
test('plain mode needs both', () => { assert.equal(plainOn({ plainMode: true }, true), true); for (const [f, m] of [[{ plainMode: true }, false], [{ plainMode: false }, true], [{}, true], [null, true], [{ plainMode: 1 }, true]] as const) assert.equal(plainOn(f as any, m), false); });
test('vibration: off by default, Android only, two strengths', () => {
  const on = { hapticControls: true }; assert.equal(buzzMs(on, 'android', 'off'), 0); assert.ok(buzzMs(on, 'android', 'light') > 0 && buzzMs(on, 'android', 'strong') > buzzMs(on, 'android', 'light'));
  assert.equal(buzzMs({}, 'android', 'strong'), 0); assert.equal(buzzMs(on, 'ios', 'strong'), 0); assert.equal(buzzOffered(on, 'web'), false);
});
test('what was saved is cleaned', () => { assert.deepEqual(cleanComfort(null), { plain: false, buzz: 'off' }); assert.deepEqual(cleanComfort({ plain: 'yes', buzz: 'max' }), { plain: false, buzz: 'off' }); assert.deepEqual(cleanComfort({ plain: true, buzz: 'light' }), { plain: true, buzz: 'light' }); });
test('wired: animations, backgrounds, Glow home, taps', () => {
  assert.match(src('src/lib/motion.tsx'), /osReduce \|\| adminOff\(\) \|\| isPlain\(\)/); assert.match(src('src/components/UI.tsx'), /plain \? null : background/);
  assert.match(src('src/screens/Social.tsx'), /sparkOn && !plain/); assert.match(src('src/lib/motion.tsx'), /buzz\(\)/); assert.match(src('src/components/UI.tsx'), /buzz\(\); onChange\(!value\)/);
});
test('both switches are OFF by default on the server', () => { const s = src('../backend/app/config_resolver.py'); for (const k of ['plainMode', 'hapticControls']) assert.ok(s.includes(`BASE["features"]["${k}"] = False`), k); });
test('a phone that refuses to vibrate never stops a button', () => assert.match(src('src/lib/comfort.ts'), /try \{ Vibration\.vibrate\(ms\); \} catch/));
