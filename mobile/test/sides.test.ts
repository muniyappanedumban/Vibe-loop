import { test } from 'node:test'; import assert from 'node:assert/strict'; import { readFileSync } from 'node:fs';
import { SIDE_ROUTES, noticeShown, landOn, routeSideOpen, setSides, sideOfRoute, sideOpen } from '../src/lib/sides.ts';
import { NEVER_SWITCHED, sectionOn } from '../src/lib/sectionSwitches.ts';
const src = (f: string) => readFileSync(new URL(`../${f}`, import.meta.url), 'utf8');
import { unreadNotices } from '../src/lib/counts.ts'; import { entryShown } from '../src/lib/settingsSearch.ts';

test('a person always lands on a side that is on', () => {
  assert.equal(landOn({ social: true, chat: true }, 'social'), 'social'); assert.equal(landOn({ social: false, chat: true }, 'social'), 'chat');
  assert.equal(landOn({ social: true, chat: false }, 'chat'), 'social'); assert.equal(landOn({ social: false, chat: false }, 'chat'), null);
  assert.equal(landOn(undefined, 'chat'), 'chat'); assert.equal(sideOpen({}, 'social'), true);
});
test('one side off closes its own pages only', () => {
  const noGlow = { social: false, chat: true }, noHush = { social: true, chat: false };
  assert.equal(routeSideOpen(noGlow, 'NewPost'), false); assert.equal(routeSideOpen(noGlow, 'ChatRoom'), true);
  assert.equal(routeSideOpen(noHush, 'ChatRoom'), false); assert.equal(routeSideOpen(noHush, 'NewPost'), true);
});
test('account, safety and money owed never close with a side', () => {
  for (const r of [...NEVER_SWITCHED, 'SettingsHub', 'MyData', 'DeleteAccount', 'Devices', 'SignIn', 'Payouts', 'HushPrivacy', 'ChatBackup', 'ChangeHandle', 'EmergencyInfo', 'SafeCircle', 'SafetyCentre', 'Wallet', 'MyReceipts', 'RefundRequests', 'ContactSupport']) assert.equal(sideOfRoute(r), null, r);
});
test('pages whose server part closes with Glow are gone from the app too', () => {
  for (const r of ['Asks', 'Trails', 'TrailView', 'Fame', 'ColorDay', 'SeriesView', 'Competitions', 'VibeSphere']) assert.equal(sideOfRoute(r), 'social', r);
});
test('every listed page exists in the app', () => {
  const all = ['App.tsx', 'src/screens/extras/index.ts'].map(src).join('\n'); for (const r of SIDE_ROUTES) assert.match(all, new RegExp(`\\b${r}\\b`), r);
});
test('rows of a closed side leave every list that asks sectionOn', () => {
  setSides({ social: false, chat: true }); assert.equal(sectionOn('CreateHub', { createHub: true }), false);
  setSides({ social: true, chat: true }); assert.equal(sectionOn('CreateHub', { createHub: true }), true);
});
test('the tabs, the pages and the switch all ask the main switches', () => {
  const app = src('App.tsx'); assert.match(app, /name="Main" component=\{GlowSide\}/); assert.match(app, /name="ChatMain" component=\{HushSide\}/);
  assert.match(src('src/components/Gate.tsx'), /pageOpen\(s\.cfg as any, key\)/); assert.match(src('src/lib/openDoor.ts'), /routeSideOpen\(cfg\.modules, key\)/); assert.match(src('src/components/ModuleSwitch.tsx'), /if \(!sideOpen\(useConfig\.getState\(\)\.cfg\.modules, m\)\) \{ flash\([^\n]*return; \}/);
  assert.match(src('src/lib/backNav.ts'), /sideOpen\(useConfig\.getState\(\)\.cfg\.modules, 'social'\)/);
});
test('notices of a closed side are gone; safety, account and money ones stay', () => {
  setSides({ social: true, chat: false });
  assert.equal(noticeShown({ module: 'chat', kind: 'message' }), false); assert.equal(noticeShown({ module: 'social', kind: 'like', route: 'ChatRoom' }), false);
  assert.ok(noticeShown({ module: 'chat', kind: 'security' }) && noticeShown({ module: 'chat', kind: 'payment' }) && noticeShown({ module: 'chat', kind: 'safety', route: 'SafeArrival' }) && noticeShown({ module: 'social', kind: 'like', route: 'PostDetail' }));
  setSides({ social: true, chat: true });
});
test('what speaks about a closed side goes too: the notice number, the passport, lessons, tour and settings', () => {
  setSides({ social: false, chat: true }); const N = [{ module: 'social', kind: 'reaction', read: false }, { module: 'social', kind: 'security', read: false }];
  assert.equal(unreadNotices(N as any, []), 1); setSides({ social: true, chat: false });
  const e = (id: string, route: string) => ({ id, t: id, route, side: 'glow' }) as any; assert.deepEqual([e('a', 'HushSecurity'), e('b', 'ChatMain'), e('c', 'HushPrivacy'), e('d', 'Devices')].filter(x => entryShown(x, {})).map(x => x.id), ['c', 'd']);
  setSides({ social: true, chat: true }); assert.equal(unreadNotices(N as any, []), 2);
});
test('RAJI ad help needs RAJI and the Ads Manager', () => { assert.equal(sectionOn('RjiAds', { rji: true, adsManagerApp: false }), false); assert.equal(sectionOn('RjiAds', { rji: false, adsManagerApp: true }), false); assert.equal(sectionOn('RjiAds', { rji: true, adsManagerApp: true }), true); });
