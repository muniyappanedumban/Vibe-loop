import test from 'node:test';
import assert from 'node:assert/strict';
import { dotBottom, sideNav, sideWidth, useRajiSide } from '../src/lib/rajiSide';

test('the panel leaves room for the page', () => {
  assert.equal(sideWidth('side', 1440), 380); assert.equal(sideWidth('wide', 1440), 640); assert.equal(sideWidth('wide', 1000), 440);
});
test('Back closes the panel, opening a page goes to the page beside it', () => {
  const went: any[] = []; let closed = 0; const nav = sideNav({ isReady: () => true, navigate: (r, p) => went.push([r, p]) }, () => { closed++; });
  nav.goBack(); nav.navigate('CityMap', { lat: 1 }); assert.equal(closed, 1); assert.deepEqual(went, [['CityMap', { lat: 1 }]]);
});
test('closed until asked for', () => { const s = useRajiSide.getState(); assert.equal(s.open, false); s.toggle(); assert.equal(useRajiSide.getState().open, true); s.close(); assert.equal(useRajiSide.getState().open, false); });
test('in a chat the RAJI button stands above the writing row and waits while the tools fill the screen', () => {
  assert.equal(dotBottom('ChatRoom', 120, false, 700), 132); assert.equal(dotBottom('ChatRoom', 60, false, 700), 96); assert.equal(dotBottom('ChatRoom', 400, false, 700), null);
  assert.equal(dotBottom('Home', 400, false, 700), 96); assert.equal(dotBottom('Home', 0, true, 700), 112); assert.equal(dotBottom('ChatRoom', 0, false, 700), 96);
});

test('the small button goes to the nearer side and stays whole on the page', async () => {
  const { DOT, dotStop } = await import('../src/lib/rajiSide.ts'); const at = (dx: number, dy: number) => dotStop(dx, dy, 0, 96, 320, 640, 96);
  assert.deepEqual(at(-20, -100), { dx: 0, dy: -100 }); assert.deepEqual(at(-200, -100), { dx: DOT.w - 320, dy: -100 });      // flat against the left edge
  assert.equal(at(0, 500).dy, 0); assert.equal(at(0, -5000).dy, 96 + DOT.h + 60 - 640);      // never on the tab bar, 60 from the top
  assert.equal(dotStop(0, 500, 0, 200, 320, 640, 200).dy, 0);      // in a chat never lower than above the writing row
  assert.deepEqual(dotStop(-600, 0, 44, 96, 640, 320, 96), { dx: DOT.w + 88 - 640, dy: 0 });      // a phone on its side: beside the camera hole on both sides
});

test('RAJI\'s button is no wider than the strip every page keeps free at its side, so it covers no control', async () => {
  const { DOT } = await import('../src/lib/rajiSide.ts'); const { S } = await import('../src/theme/tokens.ts'); const { readFileSync } = await import('node:fs'); const read = (f: string) => readFileSync(new URL('../src/' + f, import.meta.url), 'utf8');
  assert.match(read('components/UI.tsx'), /paddingHorizontal: pad \? pageSide\(S\.lg \+ 4\) : 0/); assert.ok(DOT.w <= S.lg + 4 - 4); assert.match(read('theme/appearance.ts'), /pageSide = \(was: number\) => \(slim \? Math\.min\(was, Math\.max\(SLIM\.side, DOT\.w \+ 4\)\) : was\)/);      // slim pages (OFF) keep the strip as wide as the button needs
  assert.match(read('screens/Social.tsx'), /rail: \{ position: 'absolute', right: 16,/);
  assert.match(read('components/RajiSide.tsx'), /style=\{\{ width: tabW, height: DOT\.h/); assert.doesNotMatch(read('components/RajiSide.tsx').split('export function RajiDot')[1], /hitSlop/);
});

test('no letters under 11, whatever size a screen asks for', async () => {
  const { fs, vfs } = await import('../src/theme/tokens.ts'); for (const n of [6, 8, 9, 10, 11, 12]) { assert.equal(vfs(n), 11); assert.equal(fs(n), 11); } assert.equal(vfs(20), 18);
});

test('in a Hush thread the tab is thinner than the bubbles\' side strip, so it never lies on a time or tick', async () => {
  const { DOT, tabWidth, dotStop } = await import('../src/lib/rajiSide.ts'); const { vsp } = await import('../src/theme/tokens.ts'); const { readFileSync } = await import('node:fs'); const read = (f: string) => readFileSync(new URL('../src/' + f, import.meta.url), 'utf8');
  assert.equal(tabWidth(null), DOT.w); assert.equal(tabWidth(40), DOT.w); assert.equal(tabWidth(15), 14); assert.equal(tabWidth(12), 11); assert.equal(tabWidth(3), 10);
  const chats = read('chat/screens/Chats.tsx'); assert.match(chats, /useSideFree\.setState\(\{ free: vsp\(18\) \}\)/); assert.match(chats, /paddingHorizontal: vsp\(18\)/); assert.ok(tabWidth(vsp(18)) < vsp(18));
  assert.deepEqual(dotStop(-600, 0, 0, 96, 320, 640, 96, 14), { dx: 14 - 320, dy: 0 });      // on the left side the thinner tab stays whole on the page
  assert.match(read('components/RajiSide.tsx'), /style=\{\{ width: tabW, height: DOT\.h/);
});
