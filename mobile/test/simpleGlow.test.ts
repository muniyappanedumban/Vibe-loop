import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { peopleToShare } from '../src/lib/sharePeople';
const src = (f: string) => readFileSync(new URL(`../src/${f}`, import.meta.url), 'utf8');

test('share page: people I follow, never blocked, never one whose chat is hidden, never twice', () => {
  const dm = (id: string, who: string, module: string) => ({ id, group: false, module, members: [{ id: who }] });
  const convs = [dm('g', 'a', 'glow'), dm('h', 'b', 'hush'), dm('locked', 'c', 'hush'), { id: 'grp', group: true, module: 'glow', members: [{ id: 'd' }] }];
  assert.deepEqual(peopleToShare(['a', 'b', 'c', 'd', 'e'], ['e'], convs, id => id !== 'locked'), ['b', 'd']);
});
test('simple mode keeps every tool the Profile and Home used to show', () => {
  const t = src('screens/ProfileTools.tsx');
  for (const r of ['ads.route', 'BusinessCampaignNew', 'Stash', 'CreatorInsights', 'Highlights', 'Personas', 'LifeReel', 'LearnRouteHome', 'DailySpark', 'GlowExtras', 'MeSectionCards']) assert.ok(t.includes(r), r);
});
test('pausing a video has a visible button, not only a tap', () => {
  const s = src('screens/Social.tsx'); assert.ok(s.includes("i: stopped === p.id ? 'play' : 'pause'") && s.includes('tapVideo(p), paused: simple'));
});
