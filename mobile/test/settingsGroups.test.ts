import test from 'node:test';
import assert from 'node:assert/strict';
import { grouped, SECTION_TO, CATEGORIES } from '../src/lib/settingsGroups';

const S = (id: string, name: string, may = true, why?: string) => ({ id, name, kind: 'bool', value: true, change: '/x', may, why });
const secs = [
  { id: 'shield', name: 'VibeShield', settings: [S('shield.private', 'Private account'), S('shield.twoFactor', 'Two-step sign-in'), S('shield.x', 'Gone', false, 'not yet')] },
  { id: 'hush', name: 'HushSpace', settings: [S('hush.read', 'Read receipts', false, 'set by VibeLoop')] },
  { id: 'brandnew', name: 'New', settings: [S('brandnew.a', 'Something new')] },
];

test('18 numbered categories, every R168 section mapped', () => {
  assert.equal(CATEGORIES.length, 18);
  for (const id of ['id', 'shield', 'hush', 'glow', 'connect', 'talk', 'circle', 'pulse', 'flow', 'flicks', 'blinks', 'lingo', 'sound', 'map', 'taste',
    'creator', 'plus', 'market', 'reach', 'notify', 'vault', 'assist', 'control', 'govern']) assert.ok(SECTION_TO[id], id);
});
test('unavailable rows hidden, held rows kept, rows can move, unknown sections land in Account', () => {
  const g = grouped(secs);
  assert.deepEqual(g.map(x => [x.n, x.key]), [[1, 'account'], [4, 'privacy'], [5, 'hush'], [10, 'security']]);
  const ids = g.flatMap(x => x.sections.flatMap(s => s.settings.map(t => t.id)));
  assert.ok(!ids.includes('shield.x') && ids.includes('hush.read') && ids.includes('brandnew.a'));
});
test('search by setting, section or category name', () => {
  assert.deepEqual(grouped(secs, 'two-step').map(x => x.key), ['security']);
  assert.deepEqual(grouped(secs, 'hushspace').map(x => x.key), ['hush']);
  assert.deepEqual(grouped(secs, 'privacy').map(x => x.key), ['privacy']);
  assert.deepEqual(grouped(secs, 'zzz'), []);
});
