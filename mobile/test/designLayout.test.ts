// R110 key layouts: Stage, Tiles and Aura draw their own Glow tab bar and backdrop; switching a design off restores today exactly.
import { test } from 'node:test'; import assert from 'node:assert/strict'; import { readFileSync } from 'node:fs';
import { barFor, ambientFor, cardLook, bubbleLook, headerLook, avatarLook } from '../src/theme/designLook';
import { motionStyle } from '../src/theme/designMotion';
import { authLook } from '../src/theme/authLook';
import { untr } from './untr';
import * as __fs from 'node:fs';
const __RFS = (path: Parameters<typeof __fs.readFileSync>[0], _enc?: unknown) => untr(String(__fs.readFileSync(path, 'utf8')));   // English text whether or not extract-strings ran
test('every design has its own bar (Saffron, Clean light, Midnight added by vibeloop4, R110); no design = today\'s bar', () => {
  for (const d of ['stage', 'tiles', 'aura', 'saffron', 'clean', 'midnight'] as const) assert.equal(barFor(d), d);
  for (const d of [null, undefined, 'current', 'other'] as any[]) assert.equal(barFor(d), null);
  assert.ok(ambientFor('midnight', true)); assert.equal(ambientFor('saffron', true), null); assert.equal(ambientFor('clean', false), null);
  const b = __RFS(new URL('../src/navigation/DesignTabBar.tsx', import.meta.url), 'utf8');
  assert.ok(b.indexOf("if (kind === 'saffron' || kind === 'clean')") > b.indexOf('const tab = '));   // helpers defined before use
  assert.match(b, /accessibilityRole="tab" accessibilityState=\{\{ selected: it\.focused \}\}/);
});
test('design off = today exactly: no bar, no backdrop, no card shape, today\'s motion and first screens', () => {
  assert.equal(barFor(null), null); assert.equal(ambientFor(null, false), null); assert.equal(ambientFor(null, true), null); assert.equal(cardLook(null, true), null);
  assert.equal(motionStyle(null).ms, null); assert.equal(authLook(null).heroRadius, 30);
});
test('the tab bar and the screen read the design', () => {
  assert.match(__RFS(new URL('../src/navigation/TabBar.tsx', import.meta.url), 'utf8'), /const bar = barFor\(partOf\('bar'\)\)/);
  const ui = __RFS(new URL('../src/components/UI.tsx', import.meta.url), 'utf8'); assert.match(ui, /ambientFor\(dsg, isDark\(\)\)/); assert.match(ui, /inTabs && room\.right > 0 && \{ paddingRight: \(pad \? pageSide\(S\.lg \+ 4\) : 0\) \+ room\.right \}/);
});

test('Hush bubbles: Saffron, Clean light and Midnight shape them; today and the other designs are unchanged', () => {
  for (const d of [null, undefined, 'current'] as any[]) for (const me of [true, false]) assert.equal(bubbleLook(d, me, false), null);
  for (const d of ['stage', 'tiles', 'aura'] as const) for (const me of [true, false]) { const b = bubbleLook(d, me, true)!; assert.ok(b.borderRadius); assert.equal(b.backgroundColor, undefined); }   // readable over a chat wallpaper
  assert.equal(bubbleLook('saffron', true, false)!.borderBottomRightRadius, 2); assert.equal(bubbleLook('saffron', false, false)!.borderBottomLeftRadius, 2);
  assert.equal(bubbleLook('midnight', false, true)!.borderWidth, 1); assert.equal(bubbleLook('clean', true, true)!.borderRadius, 14);
  const c = __RFS(new URL('../src/chat/screens/Chats.tsx', import.meta.url), 'utf8'); assert.match(c, /bubbleLook\(design\(\), true, isDark\('chat'\)\)/); assert.match(c, /bubbleLook\(design\(\), false, isDark\('chat'\)\)/);
});

test('screen titles: Saffron (left, heavy, saffron rule), Clean (left, light), Midnight (centred); today and others unchanged', () => {
  for (const d of [null, undefined, 'current'] as any[]) assert.equal(headerLook(d, false), null);
  assert.deepEqual((['stage', 'tiles', 'aura'] as const).map(d => headerLook(d, false)!.align), ['left', 'left', 'center']);
  assert.deepEqual([headerLook('saffron', false)!.align, headerLook('saffron', false)!.bar], ['left', '#C2410C']);
  assert.equal(headerLook('clean', true)!.bar, null); assert.equal(headerLook('midnight', true)!.align, 'center');
  const ui = __RFS(new URL('../src/components/UI.tsx', import.meta.url), 'utf8');
  assert.match(ui, /const center = hl\?\.align \? hl\.align === 'center' : hv === 'centered' \|\| !showBack;/);
  assert.match(ui, /const showBack = !!onBack \|\| \(back && nav\.canGoBack\(\)\);/);
});
test('dark mode takes the design\'s lighter brand tint (R110 bucket: dark-mode text-primary)', () => {
  const s = __RFS(new URL('../src/theme/appearance.ts', import.meta.url), 'utf8');
  assert.match(s, /TOKENS\.social\?\.dark\?\.primary/); assert.match(s, /if \(H\.test\(sp \?\? ''\)\) C\.violet = sp/);
});
test('Hush tab bar follows the same design key (vibeloop1 R110); no design = today\'s Hush bar', () => {
  const s = __RFS(new URL('../src/chat/ChatTabBar.tsx', import.meta.url), 'utf8');
  assert.match(s, /const bar = barFor\(partOf\('bar'\)\);\n  if \(bar\) return <DesignTabBar kind=\{bar\} accent=\{CC\.teal\}/);
  assert.match(s, /iconEl: \(color: string, size: number\) => <ChatIcon/); assert.match(s, /badge: \(r\.name === 'Chats'/);
  assert.match(s, /focused: on/); assert.match(s, /const on = state\.routes\[state\.index\]\?\.key === r\.key/);
});

test('avatars: Saffron rounded squares with a saffron ring, Midnight circles with a cyan ring; today and the others unchanged', () => {
  for (const d of [null, undefined, 'stage', 'aura', 'clean'] as any[]) assert.equal(avatarLook(d, 40), null);
  assert.deepEqual(avatarLook('tiles', 40), { radius: 14, ring: null });
  assert.deepEqual(avatarLook('saffron', 40), { radius: 11, ring: '#C2410C' }); assert.deepEqual(avatarLook('midnight', 40), { radius: 20, ring: '#22D3EE' });
  const ui = __RFS(new URL('../src/components/UI.tsx', import.meta.url), 'utf8');
  assert.match(ui, /const rad = radius \?\? \(al \? al\.radius : size \/ 2\);/); assert.equal((ui.match(/borderRadius: al (\|\| radius !== undefined )?\? rad : size/g) ?? []).length, 2);      // R190: a screen's own radius; none = today
});
test('layoutFor: no design = today on every key screen; each layout design has its own variant', async () => {
  const { layoutFor } = await import('../src/theme/designLook');
  for (const d of [null, undefined] as any[]) assert.deepEqual(layoutFor(d), { feed: 'today', profile: 'today', chatList: 'today' });
  assert.equal(layoutFor('stage').feed, 'stage'); assert.equal(layoutFor('tiles').chatList, 'tiles'); assert.equal(layoutFor('aura').profile, 'glass');
});
test('Stage feed: taller photo with a name/place veil; any other design or none keeps today\'s heights and no veil', async () => {
  const { layoutFor } = await import('../src/theme/designLook');
  for (const d of [null, 'tiles', 'aura', 'saffron', 'clean', 'midnight'] as any[]) assert.notEqual(layoutFor(d).feed, 'stage');
  const s = __RFS(new URL('../src/screens/Social.tsx', import.meta.url), 'utf8');
  assert.match(s, /const stageFeed = layoutFor\(design\(\)\)\.feed === 'stage';/);
  assert.match(s, /h=\{stageFeed \? \(p\.kind === 'motion' \? 500 : 440\) : p\.kind === 'motion' \? 420 : 340\}/);   // today: 420 / 340 unchanged
  assert.match(s, /\{stageFeed \? <LinearGradient pointerEvents="none"/);
});
test('Tiles feed: a two-column grid of tiles that open the Drop; every other design and none keep today\'s list', async () => {
  const { layoutFor } = await import('../src/theme/designLook');
  for (const d of [null, 'stage', 'aura', 'saffron', 'clean', 'midnight'] as any[]) assert.notEqual(layoutFor(d).feed, 'tile');
  const s = __RFS(new URL('../src/screens/Social.tsx', import.meta.url), 'utf8');
  assert.match(s, /const look = useHomeLook\(layoutFor\(design\(\)\)\.feed === 'tile'\), tileFeed = look\.grid;/); assert.match(s, /\{tileFeed \? <TileGrid posts=\{rows\} navigation=\{navigation\} cuAt=\{cuAt\} catchUp=\{catchUpLine\} boxes=\{boxes\} \/> : rows\.slice\(0, cap\)\.map\(\(p, i\) => <React\.Fragment key=\{p\.id\}>/);
  assert.match(s, /onPress=\{\(\) => navigation\.navigate\('PostDetail', \{ id: p\.id \}\)\} accessibilityRole="button" accessibilityLabel=/);
});
test('Tiles grid keeps today\'s feed events: view pings, catch-up line, promo and ad slots (vibeloop6 read)', () => {
  const s = __RFS(new URL('../src/screens/Social.tsx', import.meta.url), 'utf8'); const g = s.slice(s.indexOf('function TileGrid('), s.indexOf('export function Home('));
  assert.match(s, /<TileGrid posts=\{rows\} navigation=\{navigation\} cuAt=\{cuAt\} catchUp=\{catchUpLine\} boxes=\{boxes\} \/>/);
  assert.match(g, /boxes\.current\[id\] = \{ y: gy\.current \+ b\.y, h: b\.h \}/); assert.match(g, /\{i === cuAt \? <View style=\{\{ width: '100%' \}\}>\{catchUp\}<\/View> : null\}/);
  assert.match(g, /\{p\.id === promoAt \? <View style=\{\{ width: '100%' \}\}><PromoSlot placement="feed" \/><\/View> : null\}\{p\.id === adAt \? <View style=\{\{ width: '100%' \}\}><SponsoredCard place="feed" near=\{p\.id\} \/><\/View> : null\}/);
  assert.match(s, /\{i === cuAt \? catchUpLine : null\}<View onLayout/);   // today's list still draws the same line
});
test('Aura feed: the photo has rounded corners inside the glass card; other designs and none keep today\'s square photo', async () => {
  const { layoutFor } = await import('../src/theme/designLook');
  for (const d of [null, 'stage', 'tiles', 'saffron', 'clean', 'midnight'] as any[]) assert.notEqual(layoutFor(d).feed, 'glass');
  const s = __RFS(new URL('../src/screens/Social.tsx', import.meta.url), 'utf8');
  assert.match(s, /const glassFeed = layoutFor\(design\(\)\)\.feed === 'glass';/); assert.match(s, /radius=\{glassFeed \? R\.lg : undefined\}>/);   // undefined = Media's default 0 = today
});
