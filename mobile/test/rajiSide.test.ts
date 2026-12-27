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
  const { dotStop } = await import('../src/lib/rajiSide.ts'); const at = (dx: number, dy: number) => dotStop(dx, dy, 16, 96, 320, 640);
  assert.deepEqual(at(-20, -100), { dx: 0, dy: -100 }); assert.deepEqual(at(-200, -100), { dx: -244, dy: -100 });      // left edge: 320 - 16 - 48 - 244 = 12
  assert.equal(at(0, 500).dy, 72); assert.equal(at(0, -5000).dy, -436);      // 24 from the bottom, 60 from the top
  assert.equal(dotStop(0, 500, 16, 200, 320, 640, 200).dy, 0);      // in a chat never lower than above the writing row
});
