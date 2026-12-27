import { test } from 'node:test';
import assert from 'node:assert/strict';
import { STARTER, countOpen, keyWords, mostUsed, stateLine, switchFind, switchMatches, switchRank, switchWords } from '../src/easyAdmin.ts';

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
test('"story" lists Story switches before a switch that only has it inside a word', () => {
  const W: Record<string, ReturnType<typeof switchWords>> = {
    editHistory: switchWords('editHistory', { id: 'editHistory', name: 'Edited messages', purpose: 'Readers can see the earlier text of a message history' }, undefined),
    storyMaker: switchWords('storyMaker', { id: 'storyMaker', name: 'Story maker', purpose: 'Make a story from photos' }, undefined),
    groupStory: switchWords('groupStory', { id: 'groupStory', name: 'Group story', purpose: 'A story a whole group adds to' }, undefined),
    watchHistory: switchWords('watchHistory', { id: 'watchHistory', name: 'Watch history', purpose: '' }, undefined),
  };
  const rows = Object.keys(W).map(key => ({ key }));
  assert.deepEqual(switchFind(rows, 'story', k => W[k]).map(r => r.key), ['storyMaker', 'groupStory', 'editHistory', 'watchHistory']);
  assert.equal(switchRank('story', W.storyMaker), 0); assert.equal(switchRank('story', W.groupStory), 1); assert.equal(switchRank('story', W.editHistory), 3); assert.equal(switchRank('', W.editHistory), 0);
  assert.equal(switchFind(rows, '', k => W[k]).length, 4);
});
test('the line under a switch says what is true now, without machine words', () => {
  assert.equal(stateLine({ switchOn: true, mode: 'on' }), 'On'); assert.equal(stateLine({ switchOn: false }), 'Off');
  assert.match(stateLine({ switchOn: true, locked: true }), /^Saved as On, but a server lock/); assert.equal(stateLine({ switchOn: false, locked: true }), 'Off');
  assert.match(stateLine({ switchOn: true, mode: 'read_only' }), /^Look only/); assert.match(stateLine({ switchOn: true, hold: { kind: 'legal' } }), /legal reason/);
  assert.match(stateLine({ switchOn: true, essential: true }), /^Always on/); assert.equal(stateLine(undefined), '');
});

test('money and protected switches still ask for words: the settings page, and prices in My Day', async () => {
  const { readFileSync } = await import('node:fs'); const app = readFileSync(new URL('../src/App.tsx', import.meta.url), 'utf8'), day = readFileSync(new URL('../src/pages/MyDay.tsx', import.meta.url), 'utf8');
  assert.match(app, /sens !== 'normal'\) \{ const r = await ask\(`Why change/);
  assert.match(day, /careful\(what\) \? typedWhy\(what\) : noted\(what\)/); assert.match(day, /await typedWhy\(words\)/);
});
