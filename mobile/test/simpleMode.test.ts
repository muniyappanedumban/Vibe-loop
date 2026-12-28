// Simple LoopVib (owner 13 Dec): the shared shell. OFF = today's app.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { simpleOn, SIMPLE_GLOW, SIMPLE_HUSH, SIMPLE_CREATE, simpleTabFor, showFloatingChat } from '../src/lib/simpleMode.ts';
import { untr } from './untr';
import * as __fs from 'node:fs';
const __RFS = (path: Parameters<typeof __fs.readFileSync>[0], _enc?: unknown) => untr(String(__fs.readFileSync(path, 'utf8')));   // English text whether or not extract-strings ran
const src = (p: string) => __RFS(new URL(`../${p}`, import.meta.url), 'utf8');

test('off by default; on for everyone; More tools gives one person the full app back', () => {
  assert.equal(simpleOn({}, {}), false); assert.equal(simpleOn(undefined, undefined), false); assert.equal(simpleOn({ simpleMode: 'yes' }, {}), false);
  assert.equal(simpleOn({ simpleMode: true }, {}), true); assert.equal(simpleOn({ simpleMode: true }, { moreTools: true }), false);
  assert.equal(simpleOn({ simpleMode: false }, { moreTools: false }), false);
});
test('Glow has five tabs, Hush has four, each opens a screen that already exists', () => {
  assert.deepEqual(SIMPLE_GLOW.map(t => t.label), ['Home', 'Search', 'New', 'Videos', 'Profile']); assert.deepEqual(SIMPLE_GLOW.map(t => t.route), ['Home', 'Explore', 'Create', 'Motion', 'Profile']);
  assert.deepEqual(SIMPLE_HUSH.map(t => t.label), ['Chats', 'Updates', 'Calls', 'Me']); assert.deepEqual(SIMPLE_HUSH.map(t => t.route), ['Chats', 'Vibes', 'CallLog', 'ChatMe']);
  assert.equal(SIMPLE_GLOW.filter(t => t.centre).length, 1);
  const app = src('App.tsx'); const tabs = app.slice(app.indexOf('const SOCIAL_TABS'), app.indexOf('const SOCIAL_TABS') + 600);
  for (const t of SIMPLE_GLOW) assert.match(tabs, new RegExp(`\\b${t.route}\\b`));
  for (const t of SIMPLE_HUSH) assert.match(app, new RegExp(`\\b${t.route}\\b`));
  assert.equal(simpleTabFor(SIMPLE_GLOW, 'Motion').key, 'videos'); assert.equal(simpleTabFor(SIMPLE_GLOW, 'Nowhere').key, 'home');
  assert.deepEqual([...SIMPLE_CREATE], ['Post', 'Story', 'Video', 'Live']);
});
test('no floating chat button in Simple; unchanged when off', () => {
  assert.equal(showFloatingChat({ simpleMode: true }, {}, true), false); assert.equal(showFloatingChat({}, {}, true), true);
  assert.equal(showFloatingChat({ simpleMode: true }, { moreTools: true }, true), true); assert.equal(showFloatingChat({ chatBubble: false }, {}, true), false); assert.equal(showFloatingChat({}, {}, false), false);
  const app = src('App.tsx');
  assert.match(app, /chatBubble !== false && !simple \? <ChatBubble start=/); assert.match(app, /simple \? <SimpleGlowBar/); assert.match(app, /simple \? <HushTabBar \{\.\.\.p\} simple \/>/);
});
test('one hook file, and the bell in the Hush header', () => {
  assert.match(src('src/lib/simple.ts'), /export const useSimple/); assert.match(src('src/chat/ui.tsx'), /simple \? <CIconBtn name="bell"/);
  assert.match(src('src/screens/Social.tsx'), /simpleShell \? null : <OurAppsTopButton \/>/);
});
test('owner rule: Simple deletes nothing. Every screen stays registered and reachable; every switch stays', () => {
  const app = src('App.tsx');
  // 1. the screens of the app are registered whatever Simple says: the word "simple" appears only on the tab-bar and floating-button lines
  const lines = app.split('\n').filter(l => /\bsimple\b/.test(l) && !l.trim().startsWith('import'));
  for (const l of lines) assert.ok(/useSimple\(\)|tabBar=|<ChatBubble|const items = simple|Simple:/.test(l), `Simple must not gate a screen: ${l.trim().slice(0, 120)}`);
  assert.ok(!/GATED[^\n]*simple|STACK[^\n]*simple/.test(app));
  // 2. the tab navigators keep every tab the admin listed, behind the five (or four) shown in the bar
  assert.match(app, /const items = simple \? \[\.\.\.SIMPLE_GLOW[^\n]*\.\.\.listed\]/);
  assert.match(app, /const items = simple \? \[\.\.\.SIMPLE_HUSH[^\n]*\.\.\.listedChat/, 'Hush keeps all its tab screens behind the four');
  assert.match(app, /CallLog: needs\('calls', CallLog\) \}/, 'Calls is a real tab, so the bar stays');
  // 3. one switch gives a person the full app back, in Settings of both sides, and Settings search stays
  assert.match(src('src/screens/Extras.tsx'), /<SettingsFinder navigation=\{navigation\} side="glow" \/>\s*<MoreTools \/>/);
  assert.match(src('src/chat/screens/HushSettings.tsx'), /<SettingsFinder navigation=\{navigation\} side="hush" \/><MoreTools \/>/);
  assert.match(src('src/components/MoreTools.tsx'), /setMoreTools/);
  // 4. Simple adds one feature switch and takes none away
  const fc = src('../backend/app/feature_center.py'); assert.match(fc, /setdefault\("simpleMode", True\)/);   // owner 29 Dec, phone fault 7: the easy app is the default; admin OFF = the full app assert.match(fc, /setdefault\("appLayoutV2", False\)/);
});
test('Glow has its own door to messages, with the unread count, beside the bell', () => {
  assert.match(src('src/screens/Social.tsx'), /simpleShell && msgsOn \? <IconBtn name="chat"[^\n]*badge=\{glowMsgs \? msgUnread : both\['chat'\]\}[^\n]*navigate\('GlowMessages'\) : switchModule\(navigation, 'chat'\)/);
});
test('owner 13 Dec: "Story" is the one word; "Today" is no longer a name for it anywhere in the list', () => {
  const L = JSON.parse(src('../backend/app/data/plain_names.json'));
  assert.equal(L.names.Blink, 'Story'); assert.equal(L.names.Blinks, 'Stories'); assert.equal(L.names['New Blink'], 'New story');
  for (const [k, v] of Object.entries(L.names)) assert.ok(!/\bToday\b/.test(String(v)), `${k} -> ${v}`);
  assert.ok(!/Today post/.test(src('../landing/src/content/appShots.ts') + src('../landing/src/pages/Home.tsx')));
});

test('glass: the chosen tab, the other side of the switch and the Home header stay readable', () => {
  const bar = __RFS(new URL('../src/navigation/SkylineTabBar.tsx', import.meta.url), 'utf8');
  assert.match(bar, /st\.pill, t\.focused \? \{ backgroundColor: glass \? c\.accent/); assert.match(bar, /glass \? c\.onAccent/);
  assert.doesNotMatch(bar.split("t.centre ? (")[1].split(") : (")[0], /<Text/);   // no word under +
  const sw = __RFS(new URL('../src/components/ModuleSwitch.tsx', import.meta.url), 'utf8');
  assert.match(sw, /skG\?\.glass \? skG\.c\.ink : \(skG \?\? skH\)!\.c\.inkSoft/);   // owner 19 Dec: icons only, the off side stays readable
  const home = __RFS(new URL('../src/screens/Social.tsx', import.meta.url), 'utf8');
  assert.match(home, /skyHome\?\.glass \? \{ backgroundColor: skyHome\.glass\.fill/);
  assert.match(home, /paddingTop: S\.sm, paddingBottom: vsp\(2\) \}\} style=\{\{ marginHorizontal: -20, marginTop: -S\.sm \}\}/);
});

test('glass: the Hush header card is frosted and the strip behind the clock fades out', () => {
  const ui = __RFS(new URL('../src/chat/ui.tsx', import.meta.url), 'utf8');
  assert.match(ui, /s\.topCard[^\n]*skyT\?\.glass \? \{ backgroundColor: skyT\.glass\.fill/);
  const veil = __RFS(new URL('../src/components/StatusVeil.tsx', import.meta.url), 'utf8');
  assert.match(veil, /if \(!sky\?\.glass\) return <View/); assert.match(veil, /bg \+ '00'/);
  for (const f of ['../src/components/UI.tsx', '../src/chat/ui.tsx']) assert.match(__RFS(new URL(f, import.meta.url), 'utf8'), /<StatusVeil top=\{ins\.top\}/);
});
test('Messages on Glow loads the chats itself: Hush may never have been open', () => { assert.match(src('src/chat/screens/ChatListSimple.tsx'), /export function GlowMessages[\s\S]{0,400}chat\.refreshConvs\(\)[\s\S]{0,60}chat\.ensure\(\)/); });
