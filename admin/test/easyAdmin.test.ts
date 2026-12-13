import { test } from 'node:test';
import assert from 'node:assert/strict';
import { STARTER, countOpen, keyWords, mostUsed, switchMatches, switchWords } from '../src/easyAdmin.ts';

const store = () => { const m: Record<string, string> = {}; return { getItem: (k: string) => m[k] ?? null, setItem: (k: string, v: string) => { m[k] = v; } }; };

test('a switch is shown by its plain name and one line on what people notice', () => {
  const w = switchWords('addons.glow.dailySpark', { id: 'addons.glow.dailySpark', name: 'Daily Spark', purpose: 'One question a day, everyone answers', place: 'Communities' }, undefined);
  assert.deepEqual(w, { name: 'Daily Spark', notice: 'One question a day, everyone answers.', place: 'Communities', described: true });
  assert.equal(switchWords('calls', undefined, 'Voice and video calls').name, 'Voice and video calls');
});
test('a switch nobody described says so: its key in words, and no invented line', () => {
  const w = switchWords('glow.storyViewers', { id: 'glow.storyViewers', name: 'glow.storyViewers', purpose: '' }, undefined);
  assert.equal(w.name, 'Story viewers (Glow)'); assert.equal(w.notice, ''); assert.equal(w.described, false); assert.equal(keyWords('edit_history'), 'Edit history');
});
test('search finds a switch by name, line, place or key; every word must match', () => {
  const w = switchWords('addons.glow.dailySpark', { id: 'x', name: 'Daily Spark', purpose: 'One question a day', place: 'Communities' }, undefined);
  assert.ok(switchMatches('question day', 'addons.glow.dailySpark', w)); assert.ok(switchMatches('DAILYSPARK', 'addons.glow.dailySpark', w)); assert.ok(switchMatches('communities', 'k', w));
  assert.ok(!switchMatches('question payment', 'addons.glow.dailySpark', w)); assert.ok(switchMatches('', 'k', w));
});
test('most used pages: own use first, then the starter list, only pages the person may open', () => {
  const s = store(); const allowed = ['users', 'payouts', 'zones', 'switchdesk'];
  assert.deepEqual(mostUsed(allowed, STARTER, s), ['switchdesk', 'users', 'payouts']);
  countOpen('zones', s); countOpen('zones', s); countOpen('payouts', s); countOpen('secret', s); countOpen('dashboard', s);
  assert.deepEqual(mostUsed(allowed, STARTER, s), ['zones', 'payouts', 'switchdesk', 'users']);
  assert.deepEqual(mostUsed(allowed, STARTER, s, 2), ['zones', 'payouts']);
  s.setItem('vl.admin.used', 'not json'); assert.deepEqual(mostUsed(allowed, STARTER, s), ['switchdesk', 'users', 'payouts']);
});
