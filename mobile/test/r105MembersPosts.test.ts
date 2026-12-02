// R105 (owner, 2 Dec): members-only posts at two levels. One test per state: admin OFF hides everything; admin ON + creator ON shows it.
import { test } from 'node:test'; import assert from 'node:assert/strict'; import { readFileSync } from 'node:fs';
import { membersPostsOn, lockTiers, offerMembers, membersBody, joinToSee } from '../src/lib/membersPostsRules';
const ON = { membersPosts: true, 'glow.membersPosts': true };
const tiers = [{ id: 't2', name: 'Gold', price: 29900, active: true, memberPosts: 4 }, { id: 't1', name: 'Fan', price: 9900, active: true, memberPosts: 4 }, { id: 'tx', name: 'Old', price: 5000, active: false }];
test('admin OFF (default, missing, or only one of the two keys, or truthy non-true): nothing shows anywhere', () => {
  for (const f of [{}, null, undefined, { membersPosts: true }, { 'glow.membersPosts': true }, { membersPosts: 'true', 'glow.membersPosts': 1 }]) {
    assert.equal(membersPostsOn(f as any), false); assert.equal(offerMembers(f as any, tiers), false); assert.equal(joinToSee(f as any, tiers), null);
  }
});
test('admin ON but creator level off (no active tier): no Members option', () => {
  assert.equal(offerMembers(ON, []), false); assert.equal(offerMembers(ON, [{ id: 'tx', name: 'Old', price: 5000, active: false }]), false); assert.equal(offerMembers(ON, null), false);
});
test('both levels ON: Members offered; tiers cheapest first; only own active tiers can be sent', () => {
  assert.equal(offerMembers(ON, tiers), true); assert.deepEqual(lockTiers(tiers).map(t => t.id), ['t1', 't2']);
  assert.deepEqual(membersBody('members', 't2', tiers), { audience: 'members', minTier: 't2' });
  assert.deepEqual(membersBody('members', null, tiers), { audience: 'members' });
  assert.deepEqual(membersBody('members', 'tx', tiers), { audience: 'members' });         // inactive tier: any member
  assert.deepEqual(membersBody('members', 'someone_elses', tiers), { audience: 'members' });
  assert.deepEqual(membersBody('public', 't2', tiers), { audience: 'public' });            // minTier never leaks onto other audiences
});
test('Join to see: non-member gets every tier, a lower-tier member gets Upgrade to higher ones, top-tier member or no posts = nothing', () => {
  assert.deepEqual(joinToSee(ON, tiers), { count: 4, offer: lockTiers(tiers), upgrade: false });
  const lower = tiers.map(t => (t.id === 't1' ? { ...t, joined: true } : t)); assert.deepEqual(joinToSee(ON, lower)?.offer.map(t => t.id), ['t2']); assert.equal(joinToSee(ON, lower)?.upgrade, true);
  assert.equal(joinToSee(ON, tiers.map(t => (t.id === 't2' ? { ...t, joined: true } : t))), null);
  assert.equal(joinToSee(ON, tiers.map(t => ({ ...t, memberPosts: 0 }))), null);
});
test('screens use the rules and read the admin switch from config', () => {
  const st = readFileSync(new URL('../src/screens/Studio.tsx', import.meta.url), 'utf8'), pm = readFileSync(new URL('../src/screens/PostMedia.tsx', import.meta.url), 'utf8'), hub = readFileSync(new URL('../src/screens/Hub.tsx', import.meta.url), 'utf8');
  for (const s of [st, pm]) { assert.match(s, /offerMembers\(/); assert.match(s, /membersBody\(/); }
  assert.match(hub, /<MembersJoinCard /); assert.doesNotMatch(st + pm + hub, /useFeature\('membersPosts'\)/);
});
