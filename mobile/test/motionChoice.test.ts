// R114 port: admin "reduced" + the person's own motion choice, folded INTO useMotion (one path). Off (default) = today exactly.
import { test } from 'node:test'; import assert from 'node:assert/strict'; import { readFileSync } from 'node:fs';
import { motionLevel, NO_PICKS, pickShown, cleanPicks } from '../src/lib/motionRules';
import { untr } from './untr';
import * as __fs from 'node:fs';
const __RFS = (path: Parameters<typeof __fs.readFileSync>[0], _enc?: unknown) => untr(String(__fs.readFileSync(path, 'utf8')));   // English text whether or not extract-strings ran
const cfg = (m: any = {}) => ({ motion: m, theme: {} });
test('defaults (reduced and userControl off, no picks) give full, so every switch answers as today', () => {
  for (const mod of ['social', 'chat'] as const) { assert.equal(motionLevel(cfg(), mod, NO_PICKS, false), 'full'); assert.equal(motionLevel(cfg({ reduced: { social: false, chat: false }, userControl: { social: false, chat: false } }), mod, { social: 'off', chat: 'off' }, false), 'full'); }
});
test('a person\'s choice counts only while admin lets people choose; phone Reduce Motion and admin reduced always win', () => {
  const on = cfg({ userControl: { social: true, chat: false } });
  assert.equal(motionLevel(on, 'social', { social: 'off', chat: 'on' }, false), 'off'); assert.equal(motionLevel(on, 'chat', { social: 'on', chat: 'off' }, false), 'full');
  assert.equal(motionLevel(on, 'social', { social: 'reduced', chat: 'on' }, false), 'reduced');
  assert.equal(motionLevel(cfg(), 'social', NO_PICKS, true), 'off'); assert.equal(motionLevel(cfg({ reduced: { social: true } }), 'social', NO_PICKS, false), 'reduced');
  assert.equal(pickShown(on, 'social'), true); assert.equal(pickShown(on, 'chat'), false); assert.deepEqual(cleanPicks('junk'), { social: 'reduced', chat: 'reduced' });
});
test('useMotion goes through the same switch with the person\'s picks; Settings shows the choice only where allowed', () => {
  const m = __RFS(new URL('../src/lib/motionAllow.ts', import.meta.url), 'utf8') + __RFS(new URL('../src/lib/motion.tsx', import.meta.url), 'utf8');
  assert.match(m, /if \(motionLevel\(cfg, mod, picks, reduced\) !== 'full'\) return false;/); assert.match(m, /motionAllowed\(s\.cfg, key, rm, picks\)/);
  const e = __RFS(new URL('../src/screens/Extras.tsx', import.meta.url), 'utf8'); assert.match(e, /MOTION_MODS\.filter\(m => pickShown\(cfg, m\.key\)\)/);
});
