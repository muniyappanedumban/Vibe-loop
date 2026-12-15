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
  const went: any[] = []; let opened: string | null = '';
  const nav = deskNav({ navigate: (n: string, p: any) => went.push([n, p]), goBack() {} }, id => { opened = id; });
  nav.navigate('ChatRoom', { id: 'c1' }); nav.navigate('NewChat');
  assert.equal(opened, 'c1'); nav.goBack(); assert.equal(opened, null); assert.deepEqual(went, [['NewChat', undefined]]); assert.equal(typeof nav.goBack, 'function');
});

test('RAJI sits at the foot of both computer rails, only while both RAJI switches are on', async () => {
  const fs = await import('node:fs'); const item = fs.readFileSync('src/components/RajiRailItem.tsx', 'utf8');
  assert.match(item, /useSwitch\('raji01'\), b = useSwitch\('rji'\)/); assert.match(item, /if \(!rajiRailShown\(a, b\)\) return null;/); assert.match(item, /navigate\('RajiAsk'\)/);
  for (const f of ['src/chat/HushTabBar.tsx', 'src/navigation/GlowBar.tsx']) assert.match(fs.readFileSync(f, 'utf8'), /<RajiRailItem navigation=\{navigation\} \/>/);
});
