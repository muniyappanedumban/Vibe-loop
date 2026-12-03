// Lock Hush: notifications, links and Glow's Saved can't go round it, and "not known yet" is never "off".
import { test } from 'node:test'; import assert from 'node:assert/strict'; import { readFileSync } from 'node:fs';
import { lockCovers, lockState } from '../src/lib/hushLockRules.ts';
const src = (p: string) => readFileSync(new URL('../' + p, import.meta.url), 'utf8');
const s = (o: object) => lockState({ set: null, saved: null, tried: false, unlocked: false, ...o });
test('the setting decides; before it is loaded, what the phone remembers; neither known: wait, then ask', () => {
  assert.equal(s({ set: true }), 'ask'); assert.equal(s({ set: false }), 'open'); assert.equal(s({ set: false, saved: true }), 'open'); assert.equal(s({ set: true, saved: false }), 'ask');
  assert.equal(s({ saved: true }), 'ask'); assert.equal(s({ saved: false }), 'open'); assert.equal(s({ saved: undefined, tried: true }), 'wait'); assert.equal(s({}), 'wait'); assert.equal(s({ tried: true }), 'ask'); assert.equal(s({ set: true, unlocked: true }), 'open'); });
test('every screen with messages is covered, also an add-on opened for a chat; calls and Glow are not', () => {
  for (const x of ['ChatRoom', 'ChatMedia', 'Starred', 'ChatSearch', 'HushCatchUp', 'HushSecurity', 'HushArchive']) assert.equal(lockCovers(x, {}), true, x); assert.equal(lockCovers('TripPlanner', { convId: 'cv_1' }), true);
  for (const x of ['Call', 'GroupCall']) assert.equal(lockCovers(x, { convId: 'cv_1' }), false, x); for (const x of ['PostDetail', 'Saved', 'Settings']) assert.equal(lockCovers(x, { id: 'p1' }), false, x); });
test('wired: the central gate, the Hush tabs and the Messages tab in Saved', () => {
  assert.match(src('src/components/Gate.tsx'), /<HushLock screen=\{key\} params=/); assert.match(src('App.tsx'), /<HushLock><ChatTabsOpen \/><\/HushLock>/); assert.match(src('src/screens/MeSections.tsx'), /<HushLock><Starred/); });
