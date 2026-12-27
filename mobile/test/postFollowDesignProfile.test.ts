// 28 Dec (owner): Follow beside the name on a post, and a design as the profile picture or cover. Both OFF behind their switches.
import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
const read = (p: string) => readFileSync(new URL(p, import.meta.url), 'utf8');
test('the feed shows Follow beside the name only behind postFollowChip, never for me, the followed, the requested or the blocked, and uses the one follow of the store', () => {
  const m = read('../src/components/ElevenFeed.tsx');
  for (const x of ["useSwitch('postFollowChip')", "p.by === 'me' || s.following.includes(p.by) || s.requested.includes(p.by) || s.blocked.includes(p.by)", 'chipOn && !known ?', 'onPress={() => follow(p.by)}', "useSocial(s => s.follow)"]) assert.ok(m.includes(x), x);
  assert.ok(!m.includes("call('POST', `/edges/follow"), 'no second follow path');
});
test('the Design maker hands a square design to the profile picture and a cover-size one to the cover, only behind designToProfile, and nothing is sent before Save', () => {
  const d = read('../src/screens/DesignMaker.tsx'), e = read('../src/screens/EditProfile.tsx');
  for (const x of ["useFeature('designToProfile')", "profileOn && size === 'square'", "profileOn && size === 'cover'", "field: to === 'cover' ? 'cover' : 'avatar_social'", "navigate('EditProfile', { made:"]) assert.ok(d.includes(x), x);
  for (const x of ["'avatar_social' | 'avatar_chat' | 'cover'; uri", "['avatar_social', 'avatar_chat', 'cover'].includes(made.field)", "cover: f.cover === made!.uri ? mine : f.cover", 'cover_ready']) assert.ok(e.includes(x), x);
  assert.ok(!d.includes("uploadImage(") && !d.includes("'/me/profile'"), 'the maker itself sends nothing to the profile');
});
