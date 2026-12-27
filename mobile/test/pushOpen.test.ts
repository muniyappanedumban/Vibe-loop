import { test } from 'node:test';
import assert from 'node:assert/strict';
import { createHash } from 'node:crypto';
import { mark, opening, SAYS, tapped } from '../src/lib/pushOpen.ts';
import { untr } from './untr';
import * as __fs from 'node:fs';
const __RFS = (path: Parameters<typeof __fs.readFileSync>[0], _enc?: unknown) => untr(String(__fs.readFileSync(path, 'utf8')));   // English text whether or not extract-strings ran
test('the mark is the server’s', () => { assert.equal(mark('ExponentPushToken[abcDEF123_-xyz]', 'usr_0123456789ab'), 'dGA24eqfnzugbheTrHPIix'); assert.equal(mark('ExponentPushToken[q]', 'usr_riya'), '1iafmHBgQan3fDFpVPnBQP'); });   // the same two are in backend/tests/test_security_push.py
test('and for any token and id what node’s own sha256 gives', () => { for (let i = 0; i < 300; i++) { const t = `ExponentPushToken[${'x'.repeat(i % 70)}${i}]`, id = 'usr_' + i; assert.equal(mark(t, id), createHash('sha256').update(`${t}:${id}`).digest('base64url').slice(0, 22)); } });
const T = 'ExponentPushToken[t]';
test('whose notification is it', () => { for (const [to, token, on, here, how, id] of [['A', T, 'A', ['A', 'B'], 'open', 'A'], ['A', T, 'B', ['A', 'B'], 'switch', 'A'], ['A', T, null, ['A'], 'switch', 'A'], ['A', T, 'B', ['B'], 'elsewhere'], ['A', T, null, [], 'elsewhere'], ['A', T, 'A', [], 'elsewhere'],
  ['A', 'changed', 'A', ['A', 'B'], 'elsewhere'], ['A', 'changed', 'A', ['A'], 'elsewhere'], ['A', null, 'A', ['A', 'B'], 'unknown'], ['A', null, 'A', ['A'], 'open', 'A'], [null, T, 'A', ['A'], 'open', 'A'], [null, T, 'A', ['A', 'B'], 'unknown'], [null, T, null, ['A'], 'unknown'], [null, T, null, [], 'elsewhere']] as any) { const r: any = { how }; if (id) r.id = id; assert.deepEqual(opening(to && mark(T, to), token, on, here), r, JSON.stringify([to, token, on, here])); }
  for (const odd of ['', 5, {}, 'A']) assert.notEqual(opening(odd, T, 'A', ['A', 'B']).how, 'open'); });
const phone = (o: any = {}) => { const s: any = { on: 'B', here: ['A', 'B'], ready: true, nav: true, log: [] as string[], after: (f: () => void) => f(), ...o };
  const tap = tapped({ token: async () => { if (s.token === 'fails') throw new Error('x'); return s.token === undefined ? T : s.token; }, ready: () => s.ready, active: () => s.on, here: () => s.here, switchTo: async id => { s.log.push('switch ' + id); if (s.fail) throw new Error('x'); s.on = s.to ?? id; }, go: r => s.log.push(`${s.on} opens ${r}`), nav: () => s.nav, after: f => s.after(f), say: m => s.log.push(Object.keys(SAYS).find(k => (SAYS as any)[k] === m)!), wait: async () => { s.waited = (s.waited ?? 0) + 1; s.tick?.(s.waited); } }); return { s, tap }; };
const d = (to?: string) => ({ route: 'X', params: {}, ...(to ? { for: mark(T, to) } : {}) });
test('it is never opened as somebody else', async () => {
  for (const [o, to, log] of [[{}, 'B', ['B opens X']], [{}, 'A', ['switch A', 'A opens X']], [{}, 'C', ['elsewhere']], [{}, undefined, ['unknown']], [{ here: ['B'] }, undefined, ['B opens X']], [{ fail: true }, 'A', ['switch A', 'failed']], [{ to: 'C' }, 'A', ['switch A', 'failed']], [{ token: null }, 'B', ['unknown']], [{ token: 'fails' }, 'B', ['unknown']], [{ token: 'old' }, 'B', ['elsewhere']], [{ token: 'fails', here: ['B'] }, 'B', ['B opens X']], [{ nav: false }, 'B', []], [{ ready: false }, 'B', []]] as any) { const { s, tap } = phone(o); await tap('1', d(to)); assert.deepEqual(s.log, log, JSON.stringify([o, to])); } });
test('at the start: whose phone it is, is asked after the list has been read', async () => { const { s, tap } = phone({ ready: false, on: null, here: [], tick: (n: number) => { if (n === 3) Object.assign(s, { ready: true, on: 'B', here: ['A', 'B'] }); } }); await tap('1', d('A')); assert.deepEqual(s.log, ['switch A', 'A opens X']); });
test('while the account changes it waits, and asks again afterwards', async () => { let go: any; const { s, tap } = phone({ after: (f: () => void) => { go = f; } }); const p = tap('1', d('B')); await new Promise(r => setTimeout(r, 5)); assert.deepEqual(s.log, []); s.on = 'A'; s.after = (f: () => void) => f(); go(); await p; assert.deepEqual(s.log, ['switch B', 'B opens X']); });
test('two taps one after the other, the same tap once, none without a route', async () => { const { s, tap } = phone(); tap('1', d('A')); tap('1', d('A')); tap('2', d('B')); await tap('3', {}); assert.deepEqual(s.log, ['switch A', 'A opens X', 'switch B', 'B opens X']); });
test('a cold-start tap waits for the saved accounts to be read (vibeloop5)', async () => { const fs = await import('node:fs'); const p = __RFS(new URL('../src/lib/push.ts', import.meta.url), 'utf8'); assert.match(p, /persist\?\.hasHydrated\?\.\(\)\) return false/); });
test('the session store keeps its persist middleware, so a tap is never stuck waiting (vibeloop5)', async () => {
  const fs = await import('node:fs'); const a = __RFS(new URL('../src/lib/api.ts', import.meta.url), 'utf8');
  assert.match(a, /export const useSession = create<Session>\(\)\(persist\(/);
});

test('server route "Notices" (the Glow digest) opens the Notifications screen; other routes pass through', async () => {
  const m = await import('../src/lib/pushOpen'); assert.equal(m.routeFor('Notices'), 'Notifications'); assert.equal(m.routeFor('ChatRoom'), 'ChatRoom');
});
test('a notice without a screen isn’t a button', async () => {
  const m = await import('../src/lib/pushOpen'); const names = ['Main', 'Notifications', 'MyMeetings'];
  assert.ok(m.canOpen('MyMeetings', names) && m.canOpen('Towns', names) && m.canOpen('Anything', [])); for (const r of ['Admin', 'Notices', 'NoSuchScreen']) assert.equal(m.canOpen(r, names), false, r);
  assert.match(__RFS(new URL('../src/screens/System.tsx', import.meta.url), 'utf8'), /n\.read && !opens\(n\) \? undefined/);
});
test('the Work tab hides what is switched off, as the screen itself does', () => {
  const s = __RFS(new URL('../src/screens/NavV2Hubs.tsx', import.meta.url), 'utf8');
  assert.match(s, /sectionOn\(x\.route, cfg\.features\)/); for (const r of ['ProHome', 'Jobs']) assert.match(s, new RegExp(`route: '${r}'[^}]*flag: 'glow\\.jobs'`));
});
test('a tapped notification always lands somewhere: a tab in its section, its screen, or the notices', async () => {
  const { landing } = await import('../src/lib/pushOpen'); const names = ['Main', 'ChatMain', 'CallLog', 'ChatRoom', 'TownRoom', 'Notifications'];
  assert.deepEqual(landing('Calls', names), { screen: 'CallLog' }); assert.deepEqual(landing('Town', names), { screen: 'TownRoom' }); assert.deepEqual(landing('Home', names), { tab: 'social', screen: 'Home' });
  assert.deepEqual(landing('Marketplace', names), { screen: 'Notifications' }); assert.deepEqual(landing('ChatRoom', []), { screen: 'ChatRoom' });
  const s = __RFS(new URL('../src/chat/screens/Parity.tsx', import.meta.url), 'utf8'); assert.match(s, /r\.incoming \|\| r\.peer \? <CallRoom/);   // never a call to nobody
});

test('a friend request opens the Friends page when the bar has no Friends tab (APK 219: it opened the chat list)', async () => {
  const { pageFor } = await import('../src/lib/pushOpen');
  assert.equal(pageFor('Friends', ['Chats', 'Vibes', 'ChatMe']), 'HushFriendsPage'); assert.equal(pageFor('Friends', ['Chats', 'Friends']), null); assert.equal(pageFor('Chats', []), null);
  const s = __RFS(new URL('../src/components/ModuleSwitch.tsx', import.meta.url), 'utf8'); assert.match(s, /pageFor\(scr, navItems/);
  const app = __RFS(new URL('../App.tsx', import.meta.url), 'utf8');      // by its own name, before the new bar turns Friends into Inbox: a tap, a link into the app and a web address
  assert.equal(pageFor('Friends', ['Inbox', 'Rooms', 'Work', 'VaultTab', 'HushMe']), 'HushFriendsPage'); assert.equal(app.split('const own = pageOf(route), r = tabAlias(route); if (own)').length, 3); assert.match(app, /const own = rawTarget && pageOf\(rawTarget\);\s+if \(own\) navRef\.navigate/);
});
test('the start screen has the look\'s own background; Send stays in sight while a photo is edited', () => {
  assert.match(__RFS(new URL('../src/components/LaunchSplash.tsx', import.meta.url), 'utf8'), /s\.bg : START\.blue/);
  const m = __RFS(new URL('../src/chat/MarkupSheet.tsx', import.meta.url), 'utf8'); assert.ok(m.indexOf('</ScrollView>') < m.indexOf("onPress={() => send("));
});
