import test from 'node:test';
import assert from 'node:assert/strict';
import { sideNav, sideWidth, useRajiSide } from '../src/lib/rajiSide';

test('the panel leaves room for the page', () => {
  assert.equal(sideWidth('side', 1440), 380); assert.equal(sideWidth('wide', 1440), 640); assert.equal(sideWidth('wide', 1000), 440);
});
test('Back closes the panel, opening a page goes to the page beside it', () => {
  const went: any[] = []; let closed = 0; const nav = sideNav({ isReady: () => true, navigate: (r, p) => went.push([r, p]) }, () => { closed++; });
  nav.goBack(); nav.navigate('CityMap', { lat: 1 }); assert.equal(closed, 1); assert.deepEqual(went, [['CityMap', { lat: 1 }]]);
});
test('closed until asked for', () => { const s = useRajiSide.getState(); assert.equal(s.open, false); s.toggle(); assert.equal(useRajiSide.getState().open, true); s.close(); assert.equal(useRajiSide.getState().open, false); });
