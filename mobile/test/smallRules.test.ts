import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { oneTimer, oneVoice, followBackId, areaName, keepTyped } from '../src/lib/smallRules';
import { untr } from './untr';
import * as __fs from 'node:fs';
const __RFS = (path: Parameters<typeof __fs.readFileSync>[0], _enc?: unknown) => untr(String(__fs.readFileSync(path, 'utf8')));   // English text whether or not extract-strings ran
const src = (f: string) => __RFS(`src/${f}`, 'utf8');
test('a second message stays its full time (row 691)', t => {
  t.mock.timers.enable({ apis: ['setTimeout'] });
  const later = oneTimer(); const gone: string[] = [];
  later(() => gone.push('first'), 2600); t.mock.timers.tick(2000); later(() => gone.push('second'), 2600);
  t.mock.timers.tick(2599); assert.deepEqual(gone, []); t.mock.timers.tick(1); assert.deepEqual(gone, ['second']);
  assert.match(src('components/UI.tsx'), /later\(\(\) => setT\(null\), 2600\)/);
});
test('one clip in the feed has sound at a time (row 564)', () => {
  const v = oneVoice(); const a = Symbol('a'), b = Symbol('b'); let told = 0; const leave = v.join(a, () => told++);
  assert.ok(v.muted(a) && v.muted(b));
  v.set(a, true); assert.ok(!v.muted(a) && v.muted(b));
  v.set(b, true); assert.ok(v.muted(a) && !v.muted(b)); assert.equal(told, 2);
  v.set(a, false); assert.ok(!v.muted(b), 'muting a quiet clip leaves the other one on');
  v.silence(); assert.ok(v.muted(a) && v.muted(b));
  v.set(a, true); leave(); assert.ok(v.muted(a), 'a clip that left the screen is quiet');
  assert.match(src('components/VideoClip.tsx'), /voice\.muted\(me\)/);
});
test('vidFeedSound: the next feed card follows the last sound tap', () => {
  const v = oneVoice(); const a = Symbol('a'), b = Symbol('b');
  assert.equal(v.wants(), false); v.set(a, true); assert.equal(v.wants(), true);
  v.take(b); assert.ok(v.muted(a) && !v.muted(b));
  v.set(b, false); assert.equal(v.wants(), false); assert.ok(v.muted(b));
});
test('follow back is offered for a new follower only (row 569)', () => {
  const n = { kind: 'follow', params: { id: 'u2' } };
  assert.equal(followBackId(n, [], []), 'u2');
  assert.equal(followBackId(n, ['u2'], []), null); assert.equal(followBackId(n, [], ['u2']), null);
  assert.equal(followBackId({ kind: 'like', params: { id: 'u2' } }, [], []), null); assert.equal(followBackId({ kind: 'follow' }, [], []), null);
  assert.match(src('screens/System.tsx'), /followBackId\(/);
});
test('a place is shown as a name, never as numbers (row 665)', () => {
  for (const s of ['Near 12.97, 77.59', '12.9716,77.5946', '', null, undefined]) assert.equal(areaName(s), '');
  for (const s of ['Koramangala, Bengaluru', 'Sector 12, Noida']) assert.equal(areaName(s), s);
  assert.doesNotMatch(src('components/LocationPicker.tsx'), /Near \$\{/);
  assert.doesNotMatch(src('chat/smart.tsx'), /\{tk\.name \|\|/);
});
test('a reload never replaces what a person is typing', () => {
  assert.equal(keepTyped('', undefined, 'Trip'), 'Trip'); assert.equal(keepTyped('Trip', 'Trip', 'Trek'), 'Trek'); assert.equal(keepTyped('Trip to G', 'Trip', 'Trek'), 'Trip to G');
  assert.equal((src('chat/screens/GroupInfo.tsx').match(/=> keepTyped\(t, /g) ?? []).length, 3); assert.match(src('screens/BrandEnquiry.tsx'), /setNote\(n => keepTyped\(/);
});
