import test from 'node:test';
import assert from 'node:assert/strict';
import { isDesk, deskNav, DESK_MIN } from '../src/lib/webDesk';

test('WhatsApp-Web layout only on a wide browser with the switch on', () => {
  assert.equal(isDesk('web', 1280, true), true);
  assert.equal(isDesk('web', 1280, false), false);
  assert.equal(isDesk('web', DESK_MIN - 1, true), false);
  assert.equal(isDesk('android', 2000, true), false);
});

test('opening a chat fills the right side; other pages still navigate', () => {
  const went: any[] = []; let opened: any = 'x';
  const nav = deskNav({ navigate: (n: string, p: any) => went.push([n, p]), replace: (n: string, p: any) => went.push(['r:' + n, p]), push() {}, goBack() {} }, p => { opened = p; });
  nav.navigate('ChatRoom', { id: 'c1' }); assert.deepEqual(opened, { name: 'ChatRoom', params: { id: 'c1' } });
  nav.navigate('NewChat'); assert.equal(opened.name, 'NewChat');                  // contacts open on the right too
  nav.replace('ChatRoom', { id: 'c2' }); assert.equal(opened.params.id, 'c2');      // New chat -> the chat it starts, in the same place
  nav.goBack(); assert.equal(opened, null);
  nav.navigate('Settings'); assert.deepEqual(went, [['Settings', undefined]]);
});

test('RAJI sits at the foot of both computer rails, only while both RAJI switches are on', async () => {
  const fs = await import('node:fs'); const item = fs.readFileSync('src/components/RajiRailItem.tsx', 'utf8');
  assert.match(item, /useSwitch\('raji01'\), b = useSwitch\('rji'\)/); assert.match(item, /if \(!rajiRailShown\(a, b\)\) return null;/); assert.match(item, /navigate\('RajiAsk'\)/);
  for (const f of ['src/chat/HushTabBar.tsx', 'src/navigation/GlowBar.tsx']) assert.match(fs.readFileSync(f, 'utf8'), /<RajiRailItem navigation=\{navigation\} \/>/);
});

test('wide browser without the rail: one centred column', async () => {
  const { webCol, WEB_COL } = await import('../src/lib/webDesk');
  assert.equal(webCol('web', 1440, false), true); assert.equal(webCol('web', 1024, false), true);
  assert.equal(webCol('web', 390, false), false); assert.equal(webCol('web', 1440, true), false); assert.equal(webCol('ios', 1440, false), false);
  assert.ok(WEB_COL >= 420);   // tab bars are 420-440 wide
  // 26 Dec: the column stands in a row. alignSelf 'center' centres up and down there: the page lost its height and no button could be reached on a computer.
  const app = (await import('node:fs')).readFileSync('App.tsx', 'utf8'); assert.match(app, /<View style=\{\{ flex: 1, flexDirection: 'row', justifyContent: 'center' \}\}><View style=\{\[\{ flex: 1, minWidth: 0 \}, col && \{ width: '100%', maxWidth: WEB_COL, (?!alignSelf)/);
});

test('a page in the one column has the column\'s width, not the window\'s', async () => {
  const { pageRoom, WEB_COL } = await import('../src/lib/webDesk'); const fs = await import('node:fs');
  assert.equal(pageRoom('web', 1280, false), WEB_COL); assert.equal(pageRoom('web', 768, false), WEB_COL);
  assert.equal(pageRoom('web', 1280, true), 1280);      // beside the rail the page has the window
  assert.equal(pageRoom('web', 390, false), 390); assert.equal(pageRoom('android', 1280, false), 1280);
  for (const f of ['src/screens/Onboarding.tsx', 'src/engines/DayArc.tsx']) assert.match(fs.readFileSync(f, 'utf8'), /\{ width \} = usePageWindow\(\)/);      // both stood cut off in a wide browser
});
