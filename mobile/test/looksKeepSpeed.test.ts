// Owner, 15 Dec 2026: posted videos played at half speed. A look ("Slow reveal") had set it. A look never touches the speed; a new clip starts at normal speed.
import { test } from 'node:test'; import assert from 'node:assert/strict'; import { readFileSync } from 'node:fs';
import { startSpeed } from '../src/lib/editorPreset';
const src = readFileSync(new URL('../src/screens/Studio.tsx', import.meta.url), 'utf8');
test('no look carries or sets a speed', () => {
  const looks = src.slice(src.indexOf('const LOOKS = ['), src.indexOf('];', src.indexOf('const LOOKS = [')));
  assert.equal(looks.match(/key: '/g)?.length, 6); assert.ok(!/speed/.test(looks)); assert.ok(!/lk\.speed|was\.speed/.test(src));
});
test('a new video starts at normal speed', () => { assert.equal(startSpeed({}, 'video'), 1); assert.equal(startSpeed({}, 'image'), 1); });
