import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync, readdirSync } from 'node:fs';
import { fileURLToPath } from 'node:url';
import { CHAT_SCREENS, EMPTY, NOT_GATED, RING_SCREEN, accountKey, backupVaultText, decoyIds, gateFor, hiddenIds, maySetUp, mayLoad, pickSaved, readSaved, shownChat, decoyRooms, shownCalls, texts, vaultChatIn, withRooms, type Open, type Saved } from '../src/lib/vaultRules.ts';

import { RING_MS, callIsReal, callRang, callShown, chatMayLoad } from '../src/lib/vaultState.ts';
import { untr } from './untr';
import * as __fs from 'node:fs';
const __RFS = (path: Parameters<typeof __fs.readFileSync>[0], _enc?: unknown) => untr(String(__fs.readFileSync(path, 'utf8')));   // English text whether or not extract-strings ran

const root = fileURLToPath(new URL('..', import.meta.url)); const read = (p: string) => __RFS(root + p, 'utf8');
const V = 'cv_vault'; const base = { screen: 'ChatRoom', on: true, ready: true, ids: [V], open: null as Open };
const g = (o: object) => gateFor({ ...base, params: { id: V }, ...o });

test('locked: the pad; real PIN: the chat; decoy: as if it did not exist', () => { assert.equal(g({}), 'pad'); assert.equal(g({ open: 'real' }), 'show'); assert.equal(g({ open: 'decoy' }), 'gone'); });
for (const params of [{ id: V }, { convId: V }, { cid: V }, { chat: { id: V } }, { incoming: { call: { convId: V } } }, { list: ['x', V] }, { title: 'x', whatever: V }])
  test('found in ' + JSON.stringify(params), () => { for (const screen of ['ChatRoom', 'ChatMedia', 'GroupInfo', 'Pacts', 'SomeFutureScreen']) assert.equal(g({ params, screen }), 'pad'); });
test('a message id alone leads to its chat (SnapView)', () => assert.equal(g({ screen: 'SnapView', params: { url: '/m/x', msgId: 'm1' }, chatOfMessage: (i: string) => (i === 'm1' ? V : undefined) }), 'pad'));
test('other chats and other screens are untouched', () => { for (const params of [{ id: 'cv_a' }, { id: 'post1' }, undefined, null, {}, { n: 5 }]) assert.equal(g({ params }), 'show'); });
test('calls ring without the PIN', () => { assert.deepEqual([...NOT_GATED], ['Call']); assert.equal(g({ screen: 'Call', params: { incoming: { convId: V } } }), 'show');
  for (const o of [{}, { ready: false }, { open: 'decoy' }]) assert.equal(g({ screen: RING_SCREEN, params: { convId: V }, callIsReal: (c: string) => c === V, ...o }), 'show'); });
test('a group call that is not real (a link): PIN, decoy finds nothing, and nothing before the list is read', () => { const o = { screen: RING_SCREEN, params: { convId: V, ring: 1, callId: 'demo' }, callIsReal: () => false }; assert.deepEqual([g(o), g({ ...o, open: 'decoy' }), g({ ...o, ready: false })], ['pad', 'gone', 'wait']); });
test('real group calls: a ring for a minute, or on screen; not the chat before or after', () => { const c = 'cv_r'; assert.equal(callIsReal(c, 0), false); callRang(c, 1000); assert.deepEqual([callIsReal(c, 1000), callIsReal(c, 1000 + RING_MS), callIsReal(c, 0), callIsReal('cv_x', 1000)], [true, false, false, false]); callShown(c, true); assert.ok(callIsReal(c, 9e15)); callShown(c, false); assert.equal(callIsReal(c, 1001), false); });
test('SnapView: a message nobody can name does not open while there is a vault', () => { const s = (o: object, params: object = { msgId: 'm9' }) => g({ screen: 'SnapView', params, ...o }); assert.deepEqual([s({}), s({ open: 'decoy' }), s({ open: 'real' }), s({ ids: [] }), s({}, { msgId: 'm9', convId: 'cv_a' }), s({}, { msgId: 'm9', convId: V }), s({}, { url: '/m' })], ['gone', 'gone', 'show', 'show', 'show', 'pad', 'gone']); });
test('voice notes: leaving the screen counts as covered; the limit is explained where the PIN is asked', () => { assert.match(read('src/chat/VoiceNote.tsx'), /covered: \(\) => gone\.current \|\| now\.current\.covered/); assert.match(read('src/chat/VoiceNote.tsx'), /gone\.current = true; stop\(false\)/); assert.equal([...read('src/chat/vault.tsx').matchAll(/After 5 wrong PINs you wait/g)].length, 2); });
test('lifting the finger always reaches the recorder, also before it has begun', () => {
  const s = read('src/chat/screens/Chats.tsx');      // held is set before the recorder is asked to start, so a lift while it starts is told too; a tap (simple version) has its own Delete and Send
  assert.match(s, /onLongPress=\{canVoice \? \(\) => \{ held\.current = true; setHands\(false\); record\(\); \}/); assert.match(s, /onPressOut=\{\(\) => \{ micAt\.current = null; if \(held\.current\) \{ held\.current = false; voice\.stop\(true\); \} \}\}/);
});
test('the phone side: waits for the signed-in accounts, and makes the tabs of a browser take turns', () => { const t = read('src/chat/vault.tsx'); assert.match(t, /tabs: web \? \{ ok: !!\(globalThis as any\)\.navigator\?\.locks, run: f => \(globalThis as any\)\.navigator\.locks\.request\('vibeloop\.vault', f\) \} : undefined,/); });
test('a group call counts only once it rang or was joined', () => assert.match(read('src/chat/screens/GroupCall.tsx'), /const real = useRef\(callIsReal\(prm\.convId\)\); if \(phase === 'in'\) real\.current = true;[^]*if \(!counts\) return; callShown/));
test('rooms go with their group', () => { const c = [{ id: 'g' }, { id: 'r1', parent: 'g' }, { id: 'r2', parent: 'other' }, { id: 'x', parent: null }]; assert.deepEqual(withRooms(['g'], c), ['g', 'r1']); assert.deepEqual(withRooms(['r1'], c), ['r1']); assert.deepEqual(withRooms([], c), []); assert.deepEqual(withRooms(['gone'], c), ['gone']); });
test('a chat not in the list yet waits only when there is a vault', () => { const l = (o: object) => g({ params: { id: 'cv_new' }, listed: false, ...o }); assert.deepEqual([l({}), l({ open: 'decoy' }), l({ open: 'real' }), l({ ids: [] }), l({ listed: true }), l({ screen: 'PostDetail', params: { id: 'p1' } }), l({ params: { id: V } })], ['wait', 'wait', 'show', 'show', 'show', 'show', 'pad']); });
test('call log: nobody from a hidden 1:1 chat', () => {
  const convs = [{ id: V, group: false, members: [{ id: 'p' }] }, { id: 'cv_g', group: true, members: [{ id: 'q' }] }, { id: 'cv_a', group: false, members: [{ id: 'q' }] }]; const rows = [{ k: 1, peer: { id: 'p' } }, { k: 2, peer: { id: 'q' } }, { k: 3, convId: V }, { k: 4, peer: null }];
  const s = (o: object) => shownCalls({ on: true, ready: true, listed: true, ids: [V, 'cv_g'], ...o }, rows, convs).map(r => r.k);
  assert.deepEqual([s({}), s({ listed: false }), s({ ready: false }), s({ ids: [], listed: false }), s({ on: false })], [[2, 4], [], [], [1, 2, 3, 4], [1, 2, 3, 4]]);
  assert.match(read('src/chat/screens/Parity.tsx'), /const rows = all && groups && shownCalls\(vault, groupsOn \? withGroups\(all, .*?\) : all, convs\)/);
});
test('decoy rooms', () => { const c = [{ id: 'r1', parent: 'd' }, { id: 'r2', parent: 'g' }, { id: 'r3', parent: 'd' }]; assert.deepEqual(decoyRooms({ ...EMPTY, ids: ['g', 'r3'], dec: ['d'] }, null, c), ['d', 'r1']); assert.deepEqual(decoyRooms(null, null, c), []); });
test('before the vault answers, the chat store may load nothing', () => assert.equal(chatMayLoad('cv_any'), false));
test('backup text: locked says left out; decoy reads like real; nothing without a vault', () => { const b = (o: object, pin = true) => backupVaultText({ on: true, ready: true, open: null, ...o }, pin); assert.match(b({})!, /left out/); assert.equal(b({ open: 'decoy' }), b({ open: 'real' })); assert.match(b({ open: 'real' })!, /included/); assert.deepEqual([b({}, false), b({ on: false })], [null, null]); assert.match(b({ ready: false })!, /no backup/); assert.match(read('src/chat/screens/ChatBackup.tsx'), /\{vaultText \?/); });
test('list not read: every possible chat waits, nothing else does', () => {
  for (const o of [{ params: { id: 'cv_a' } }, { params: { id: V } }, { screen: 'Pacts', params: { convId: 'cv_a' } }, { screen: 'X', params: { m: 'cm_1' } }, { screen: 'X', params: { id: 'odd' }, isChat: (i: string) => i === 'odd' }, { screen: 'ChatRoom', params: undefined }]) assert.equal(g({ ready: false, ...o }), 'wait');
  for (const o of [{ screen: 'PostDetail', params: { id: 'p1' } }, { screen: 'Settings', params: undefined }, { screen: 'Call', params: { convId: V } }]) assert.equal(g({ ready: false, ...o }), 'show');
});
test('admin switch off: no gate (as today)', () => assert.equal(g({ on: false }), 'show'));
test('odd parameters are safe', () => { const loop: any = { a: 1 }; loop.self = loop; assert.equal(vaultChatIn(loop, [V]), null); assert.equal(vaultChatIn({ a: { b: { c: { d: V } } } }, [V]), V); assert.deepEqual(texts([null, undefined, 1, true, '', 'x']), ['x']); });
test('loading and marking read: never while locked, with the decoy, or before the list is known', () => {
  const m = (o: object, id = V) => mayLoad({ on: true, ready: true, ids: [V], open: null, ...o }, id);
  assert.deepEqual([m({}), m({ open: 'decoy' }), m({ ready: false }), m({ ready: false }, 'cv_a'), m({ open: 'real' }), m({}, 'cv_a'), m({ on: false })], [false, false, false, false, true, true, true]);
});
test('lists: vault chats never, open or not; nothing before the list is known', () => {
  const s = (o: object, id: string | null = V) => shownChat({ on: true, ready: true, ids: [V], ...o }, id);
  assert.deepEqual([s({}), s({ open: 'real' }), s({}, 'cv_a'), s({ ready: false }, 'cv_a'), s({}, null), s({ on: false })], [false, false, true, false, true, true]);
});
const sv = (ids: string[], pin = 'p'): Saved => ({ salt: 's', pin, ids });
test('per account: own list wins; without one the old list is used, whatever the chats look like', () => { const old = sv(['a1']); const own = sv(['b1']); assert.equal(pickSaved(own, old), own); assert.equal(pickSaved(null, old), old); assert.equal(pickSaved(null, null), null); assert.equal(pickSaved({ ...EMPTY }, old), null); });
test('a new PIN only when the list was read and is empty, the old one included', () => { const f = (...a: Parameters<typeof maySetUp>) => maySetUp(...a); assert.deepEqual([f(true, null, null), f(true, { ...EMPTY }, sv(['x'])), f(false, null, null), f(true, sv([]), null), f(true, null, sv([])), f(true, null, sv(['x'])), f(true, { ...EMPTY, ids: ['x'] }, null), f(true, { ...EMPTY, dec: ['x'] }, null)], [true, true, false, false, false, false, false, false]); });
test('a reset list does not bring the old one back', () => assert.deepEqual(hiddenIds({ ...EMPTY }, sv(['a1'])), []));
test('old entries stay hidden until the account has its own list; the decoy\'s list is hidden too', () => { assert.deepEqual(hiddenIds(null, sv(['a1', 'b1'])), ['a1', 'b1']); assert.deepEqual(hiddenIds({ ...sv(['a']), dec: ['d'] }, null), ['a', 'd']); assert.deepEqual(decoyIds({ ...sv(['a']), dec: ['d'] }, null), ['d']); assert.deepEqual(decoyIds(null, null), []); });
test('what is not a vault is unreadable, not "no vault"', () => { const ok = { salt: 's', pin: 'p', ids: ['a'], dec: ['d'], decoy: 'x', kdf: { salt: 'k', rounds: 2000 } }; assert.equal(readSaved(ok), ok); assert.equal(readSaved(null), null); assert.ok(readSaved({ ...EMPTY }));
  for (const bad of [{}, 'x', 7, [], { ...ok, ids: 'a' }, { ...ok, ids: [1] }, { ...ok, dec: 'd' }, { ...ok, pin: 5 }, { ...ok, pin: '' }, { ...ok, decoy: 1 }, { ...ok, kdf: null }, ...[NaN, 0, -1, 1, 1999, 2000.5, 210001, '2000', undefined].map(rounds => ({ ...ok, kdf: { salt: 'k', rounds } })), { ...ok, kdf: { salt: '', rounds: 2000 } }]) assert.throws(() => readSaved(bad), undefined, JSON.stringify(bad)); });
test('the decoy opens only its own list', () => { const d = (params: object) => g({ ids: [V, 'cv_d'], dec: ['cv_d'], open: 'decoy', params }); assert.deepEqual([d({ id: 'cv_d' }), d({ id: V }), d({ a: 'cv_d', b: V }), d({ id: 'cv_o' })], ['show', 'gone', 'gone', 'show']); assert.equal(g({ ids: [V, 'cv_d'], dec: ['cv_d'], open: 'real', params: { id: 'cv_d' } }), 'show'); assert.equal(g({ ids: ['cv_d'], dec: ['cv_d'], params: { id: 'cv_d' } }), 'pad');
  const m = (open: Open, id: string) => mayLoad({ on: true, ready: true, ids: [V, 'cv_d'], dec: ['cv_d'], open }, id); assert.deepEqual([m('decoy', 'cv_d'), m('decoy', V), m('real', 'cv_d'), m(null, 'cv_d')], [true, false, true, false]); });
test('a browser is not offered the reset, and every reset asks the phone first, for the account it was asked in', () => { const t = read('src/chat/vault.tsx'); assert.match(t, /if \(web\) return <Text[^\n]*can’t be reset here/); assert.match(t, /const n = v\.visitNo\(\); const r = await LocalAuthentication\.authenticateAsync[^]{0,250}if \(!r\.success\) return[^]{0,200}await \(mine \? v\.admit\(n\) : v\.reset\(n\)\)/); assert.deepEqual(files.filter(f => /useVault\(?[^\n]*\.reset\(|\bv\.reset\(/.test(read('src/' + f))), ['chat/vault.tsx']); });
test('one storage key per account, valid for secure storage', () => { assert.notEqual(accountKey('u1'), accountKey('u2')); for (const k of [null, 'usr_1', 'a@b c/é']) assert.match(accountKey(k), /^[\w.-]+$/); });

// ---------- no screen can be added without the gate ----------
test('every stack screen goes through gate(), and gate() through the vault gate', () => {
  const app = read('App.tsx');
  assert.match(app, /const GATED = Object\.fromEntries\(Object\.entries\(STACK\)\.map\(\(\[k, Comp\]\) => \[k, gate\(k, Comp\)\]\)\)/);
  const reg = [...app.matchAll(/<Stack\.Screen\b[^>]*component=\{([^}]+)\}/g)].map(m => m[1]);
  assert.ok(reg.length > 0 && reg.every(c => ['Onboarding', 'SignIn', 'AccountRecovery', 'GlowSide', 'HushSide', 'Comp'].includes(c)) && app.includes("const GlowSide = sideGate('social', SocialTabs), HushSide = sideGate('chat', ChatTabs);") && /Object\.entries\(GATED\)\.map\(\(\[k, Comp\]\) => <Stack\.Screen/.test(app), reg.join(' | '));
  // only <Stack.Screen … component={…} … />: no children, no getComponent, no other way to make one
  for (const part of app.split('<Stack.Screen').slice(1)) { let d = 0, i = 0; for (; i < part.length; i++) { if (part[i] === '{') d++; else if (part[i] === '}') d--; else if (part[i] === '>' && !d && part[i - 1] !== '=') break; } const tag = part.slice(0, i); assert.ok(tag.endsWith('/') && /\bcomponent=\{/.test(tag) && !/getComponent|children=/.test(tag), 'Stack.Screen' + tag.slice(0, 80)); }
  assert.doesNotMatch(app, /Stack\.Screen[,)\]]|= Stack\b|getComponent/); 
  const gate = read('src/components/Gate.tsx'); const body = gate.slice(gate.indexOf('const Gated ='), gate.indexOf('Gated.displayName')); assert.equal([...body.matchAll(/\bComp\b/g)].length, 1); assert.equal([...body.matchAll(/\bBlueprintScreen\b/g)].length, 1); assert.doesNotMatch(gate, /createElement/); assert.equal([...gate.matchAll(/<Comp\b/g)].length, 1); assert.match(gate, /<VaultGate screen=\{key\} params=\{props\.route\?\.params\} navigation=\{props\.navigation\}>\{bp \? <BlueprintScreen layout=\{bp\} navigation=\{props\.navigation\} \/> : <Comp \{\.\.\.props\} \/>\}<\/VaultGate>/);
  assert.equal([...gate.matchAll(/<BlueprintScreen\b/g)].length, 1, 'a server layout is inside the gate too'); assert.equal([...gate.matchAll(/\breturn </g)].length, 1, 'no second way out that shows a screen');
});
test('the chat screens are gated where they are exported, and the bare screen is not', () => {
  const at: Record<string, string> = { ChatRoom: 'chat/screens/Chats.tsx', ChatMedia: 'chat/screens/ChatMedia.tsx', GroupInfo: 'chat/screens/GroupInfo.tsx', SnapView: 'chat/screens/Parity.tsx', WatchParty: 'screens/Chains.tsx' };
  assert.deepEqual(Object.keys(at).sort(), [...CHAT_SCREENS].sort());
  for (const [n, f] of Object.entries(at)) { const s = read('src/' + f); const inner = n === 'WatchParty' ? "withParams\\(WatchPartyScreen, \\['convId'\\], 'Watch party'\\)" : n === 'ChatRoom' ? "withParams\\(ChatRoomScreen, \\[\\], 'Chat', [^\\n]*\\)" : n + 'Screen';
    assert.match(s, new RegExp(`^export const ${n} = withVault\\('${n}', ${inner}\\);$`, 'm'), n); assert.match(s, new RegExp(`^function ${n}Screen\\(`, 'm'), n);
    assert.equal([...s.matchAll(new RegExp(`\\b${n}Screen\\b`, 'g'))].length, 2, n + 'Screen is named only where it is made and where it is wrapped'); assert.match(s, /import \{[^}]*\bwithVault\b[^}]*\} from '[./]*components\/VaultGate'/); assert.doesNotMatch(s, /export \* |export default|(const|function|let) withVault\b/); }
});
// A screen that takes a chat id is wrapped at its export, or named here with the reason why gate() is enough.
const GATE_ENOUGH: Record<string, string> = { GroupCall: 'a real call must ring and be answered without the PIN' };
test('every screen that takes a chat id is gated at its export', () => {
  const takes = /route\??\.params\??\.(convId|addTo)\b|\bcid\(route\)|\{[^}\n]*\bconvId\b[^}\n]*\} = route\??\.params/; const seen: string[] = [], bad: string[] = [];
  for (const f of files) { const t = read('src/' + f); for (const part of t.split(/^(?=(?:export )?(?:default )?(?:async )?function \w+|const \w+)/m)) { const m = part.match(/^(?:export )?(?:default )?(?:async )?(?:function|const) ([A-Z]\w*)/); if (!m || !takes.test(part.replace(/^export const \w+ = withVault[^\n]*$/gm, ''))) continue; seen.push(m[1]);
    const n = m[1].replace(/Screen$/, ''); const ok = !/^export/.test(part) && (new RegExp(`^export const ${n} = withVault\\('${n}', (${n}Screen|withParams\\(${n}Screen,[^\\n]*)\\);$`, 'm')).test(t); if (!ok && !(n in GATE_ENOUGH)) bad.push(f + ' ' + m[1]); } }
  assert.deepEqual(bad, []); assert.ok(seen.length >= 40, String(seen.length));
});
test('tabs take no chat id', () => { const app = read('App.tsx'); for (const t of ['SOCIAL_TABS', 'CHAT_TABS']) assert.doesNotMatch(app.match(new RegExp(`const ${t}[^=]*= \\{([^}]*)\\}`))![1], /ChatRoom|ChatMedia|GroupInfo/); });
const files = (readdirSync(root + 'src', { recursive: true }) as string[]).filter(f => /\.tsx?$/.test(f));
test('no screen lists chats, search results or starred messages without asking what may be shown', () => {
  const bad: string[] = [];
  for (const f of files) {
    if (/chat\/(vault\.tsx|useChat\.ts|backup\.ts)$|lib\//.test(f)) continue;
    read('src/' + f).split('\n').forEach((l, i) => {
      if (/\bconvs\??\.(filter|map|slice|reduce|flatMap)\(|\bres\?\.(map|filter)\(|\.convs\.map\(/.test(l) && /<|filter\(|map\(/.test(l) && !/shown\(|shownChat\(|hushUnread|opened\.convs|prefs\.archived|\.request\)\.length|lastSeen/.test(l)) bad.push(`${f}:${i + 1} ${l.trim().slice(0, 80)}`);
    });
  }
  assert.deepEqual(bad, []);
});
test('every list row that opens a chat is filtered, and a backup leaves the vault out while it is locked', () => {
  const bad: string[] = [];
  for (const f of files) if (!/chat\/vault\.tsx$/.test(f)) read('src/' + f).split('\n').forEach((l, i) => { if (/\.map\(/.test(l) && /navigate\('ChatRoom', \{ id: \w+\.(id|convId) \}/.test(l) && !/shown\(/.test(l) && !/newConv\(/.test(l)) bad.push(`${f}:${i + 1}`); });
  assert.deepEqual(bad.filter(b => !/screens\/Chats\.tsx/.test(b) || !/[{](list|below)\.slice\(0, drawn\)\.map/.test(read('src/' + b.split(':')[0]).split('\n')[+b.split(':')[1] - 1])), []);
  const b = read('src/chat/screens/ChatBackup.tsx'); assert.match(b, /convs = all\.filter\(c => shownChat\(vault, c\.id\) \|\| \(vault\.ready && opens\(vault, c\.id\)\)\)/); assert.match(b, /collect\(convs,/);
});
test('the chat store asks before loading, marking read, and on live messages', () => {
  const s = read('src/chat/useChat.ts'); for (const r of [/const sync = gateSync\(chatSync/, /markRead\(id: string\) \{ if \(!chatMayLoad\(id\)\) return;/, /live\.has\(ev\.convId\) && chatMayLoad\(ev\.convId\)/]) assert.match(s, r);
  assert.match(read('src/chat/vault.tsx'), /setVaultAnswer\(id => mayLoad\(vaultNow\(\), id\)\);/);
});
test('pop-ups of a chat and its players close under the cover', () => {
  for (const f of ['chat/media.tsx', 'components/ReactionSheet.tsx', 'components/MediaEditor.tsx']) assert.match(read('src/' + f), /visible=\{[^}]*&& !covered\}/, f);
  for (const f of ['chat/VoiceNote.tsx', 'components/AudioPlayer.tsx']) assert.match(read('src/' + f), /if \(covered\) try \{ player\.pause/, f);
});
test('the old list is never deleted, and written in one place only (its hashes made slow)', () => { const t = read('src/lib/vaultStore.ts'); assert.equal([...t.matchAll(/put\(OLD_KEY/g)].length, 1); for (const f of ['lib/vaultStore.ts', 'chat/vault.tsx']) assert.doesNotMatch(read('src/' + f), /deleteItemAsync|removeItem/); });
test('the text does not promise more than it does', () => { const s = read('src/chat/vault.tsx'); assert.match(s, /this phone only/); assert.doesNotMatch(s, /open only behind a separate PIN/); });
test('screens named for one chat exist', () => { const all = read('App.tsx') + read('src/screens/extras/index.ts'); for (const n of [...CHAT_SCREENS, ...NOT_GATED, RING_SCREEN]) assert.match(all, new RegExp(`\\b${n}\\b`)); });
test('a game of a hidden chat is as hidden as the chat: every door into it says which chat, and the room covers itself', () => {
  const s = read('src/chat/screens/ChatGames.tsx'); assert.match(s, /^export const ChatGameRoom = withVault\('ChatGameRoom', withParams\(ChatGameRoomScreen, \['id'\], 'Game'\)\);$/m);
  for (const f of files) for (const m of read('src/' + f).matchAll(/(?:navigate|push|replace)\((?:'ChatGameRoom'|boardOf\([^)]*\)!\.route), (\{[^}]*\})/g)) assert.match(m[1], /convId/, f);
  assert.match(s, /if \(cid !== x\.convId\) navigation\.setParams\(\{ convId: x\.convId \}\)/); assert.match(s, /if \(!g \|\| g\.convId !== cid\) return <CScreen>/);      // opened with the game alone (a link): its chat first, nothing of it until then
  const o = { screen: 'ChatGameRoom', on: true, ready: true, ids: ['cv_h'], open: null as null }; assert.equal(gateFor({ ...o, params: { id: 'gm_1', convId: 'cv_h' } }), 'pad'); assert.equal(gateFor({ ...o, params: { id: 'gm_1', convId: 'cv_x' } }), 'show'); assert.equal(gateFor({ ...o, open: 'decoy', params: { id: 'gm_1', convId: 'cv_h' } }), 'gone');
});
