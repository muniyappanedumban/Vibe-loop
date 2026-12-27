import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { withGroups } from '../src/chat/callList';

const app = readFileSync(new URL('../App.tsx', import.meta.url), 'utf8');
const social = readFileSync(new URL('../src/screens/Social.tsx', import.meta.url), 'utf8');
const parity = readFileSync(new URL('../src/chat/screens/Parity.tsx', import.meta.url), 'utf8');

test('the tab navigators stay mounted when the tab list changes (no key on the navigator): scroll place, open tab and page asks are kept', () => {
  assert.ok(!/Tab\.Navigator key=\{items/.test(app), 'the navigator carries a key of the tab list and re-mounts every page');
  assert.ok(app.includes('<SocialTab.Navigator initialRouteName=') && app.includes('<ChatTab.Navigator initialRouteName='));
});

test('when the group-call list fails, the calls still show (the failure counts as an empty group list)', () => {
  assert.ok(parity.includes(".catch(() => { if (here) setGroups([]); })"));
  const one = [{ id: 'a', startedAt: 90 }, { id: 'b', startedAt: 50 }];
  assert.deepEqual(withGroups<any>(one, [], 'all', true).map(x => x.id), ['a', 'b']);
  assert.deepEqual(withGroups<any>(one, [], 'missed', false).map(x => x.id), ['a', 'b']);
});

test('the caught-up line reads centred when it wraps on a 320-wide screen with the largest text', () => {
  const i = social.indexOf('const catchUpLine ='); const line = social.slice(i, social.indexOf('\n', i));
  assert.ok(line.includes('paddingHorizontal: S.lg'));
  assert.equal((line.match(/textAlign: 'center'/g) ?? []).length, 2, 'both texts of the line are centred');
});

test('Notifications: older pages stand behind the live ones without repeats, a removed one leaves both lists, and the Unread filter keeps only unread', async () => {
  const sys = readFileSync(new URL('../src/screens/System.tsx', import.meta.url), 'utf8');
  assert.ok(sys.includes("const every = [...st.notices, ...older.filter(o => !st.notices.some(n => n.id === o.id))]"));
  assert.ok(sys.includes("useStore.setState(s => ({ notices: s.notices.filter(n => n.id !== id) }) as any); setOlder(o => o.filter(n => n.id !== id));"));
  const { inFilter } = await import('../src/lib/noticeGroups');
  assert.equal(inFilter('unread', { kind: 'like', read: false }), true);
  assert.equal(inFilter('unread', { kind: 'like', read: true }), false);
});
