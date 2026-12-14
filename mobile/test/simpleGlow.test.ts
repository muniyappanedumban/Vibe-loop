import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { SIMPLE_ITEMS, toolsFrom, homeFrom } from '../src/lib/simplePlaces';
import { peopleToShare } from '../src/lib/sharePeople';
const src = (f: string) => readFileSync(new URL(`../src/${f}`, import.meta.url), 'utf8');

test('share page: people I follow, never blocked, never one whose chat is hidden, never twice', () => {
  const dm = (id: string, who: string, module: string) => ({ id, group: false, module, members: [{ id: who }] });
  const convs = [dm('g', 'a', 'glow'), dm('h', 'b', 'hush'), dm('locked', 'c', 'hush'), { id: 'grp', group: true, module: 'glow', members: [{ id: 'd' }] }];
  assert.deepEqual(peopleToShare(['a', 'b', 'c', 'd', 'e'], ['e'], convs, id => id !== 'locked'), ['b', 'd']);
  assert.deepEqual(peopleToShare(['b'], ['x'], convs, id => id !== 'locked', ['f', 'b', 'c', 'x']), ['f', 'b']);   // a friend I don't follow is offered too; a locked chat and a blocked person never
});
test('simple mode keeps every tool the Profile and Home used to show', () => {
  const t = src('screens/ProfileTools.tsx');
  for (const r of ['toolsFrom', 'BusinessCampaignNew', 'Stash', 'CreatorInsights', 'Highlights', 'Personas', 'LifeReel', 'LearnRouteHome', 'DailySpark', 'GlowExtras', 'MeSectionCards']) assert.ok(t.includes(r), r);
});
test("the app's list of tools is the server's list: same ids, same screens", () => {
  const py = readFileSync(new URL('../../backend/app/simple_places.py', import.meta.url), 'utf8').split('ITEMS: dict')[1].split('\n}')[0];
  const server = Object.fromEntries([...py.matchAll(/"(\w+)": \("([^"]+)", "(\w+)"/g)].map(m => [m[1], [m[2], m[3]]]));
  assert.deepEqual(Object.fromEntries(Object.entries(SIMPLE_ITEMS).map(([k, v]) => [k, [v.title, v.route]])), server);
  assert.deepEqual(toolsFrom({ simple: { tools: ['shop', 'newer'] } }).map(x => x.route), ['VibeMarket']); assert.equal(homeFrom({}), null); assert.equal(homeFrom({ simple: { home: 'rji' } })?.route, 'RjiAi');
});
test('pausing a video has a visible button, not only a tap', () => {
  const s = src('screens/Social.tsx'); assert.ok(s.includes("i: stopped === p.id ? 'play' : 'pause'") && s.includes('tapVideo(p), paused: simple'));
});
