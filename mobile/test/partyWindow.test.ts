import test from 'node:test';
import assert from 'node:assert/strict';
import { closePartyWindow, mayShrink, openPartyWindow, usePartyWindow, windowStays } from '../src/lib/partyWindow';
test('the window stays away from money, sign-in, cameras, other videos and the party page itself', () => {
  for (const r of ['WatchParty', 'Stash', 'SignIn', 'LiveCamera', 'SnapView', 'Motion', 'HushVault', null]) assert.equal(windowStays(r), false, String(r));
  for (const r of ['ChatRoom', 'Home', 'Call', 'GroupCall', 'Settings']) assert.equal(windowStays(r), true, r);
});
test('only with the switch, a video and a chat that is not locked', () => {
  assert.equal(mayShrink({ on: true, video: 'a.mp4' }), true); assert.equal(mayShrink({ on: false, video: 'a.mp4' }), false);
  assert.equal(mayShrink({ on: true, locked: true, video: 'a.mp4' }), false); assert.equal(mayShrink({ on: true, video: null }), false);
});
test('opened and closed', () => { openPartyWindow('c1', 'u1', { title: 'x' }, 5); assert.equal(usePartyWindow.getState().now?.convId, 'c1'); closePartyWindow(); assert.equal(usePartyWindow.getState().now, null); });
