// Back closes the page that asked for it, never another one (lib/onePageBack.ts), with the stack's real router.
import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { CommonActions, StackActions, StackRouter } from '@react-navigation/routers';
import { onePageBack } from '../src/lib/onePageBack';

const names = ['Main', 'ChatMain', 'NewPost', 'Settings', 'EditProfile', 'Sparks', 'ChatRoom', 'BusinessCampaign'];
const opts = { routeNames: names, routeParamList: {}, routeGetIdList: {} } as any;
const make = () => { const own = StackRouter({ initialRouteName: 'Main' } as any) as any; const r = { ...own, ...onePageBack(own) };
  let s = r.getInitialState(opts); const go = (a: any) => { const n = r.getStateForAction(s, a, opts); if (n) s = r.getRehydratedState(n, opts); return n; };
  return { go, open: (n: string) => { go(CommonActions.navigate(n)); return s.routes[s.index].key as string; }, at: () => s.routes.map((x: any) => x.name).join('>'), key: () => s.key }; };
const back = (source?: string) => ({ ...(source ? { source } : {}), ...CommonActions.goBack() });

test('the page on top closes as always, with or without saying who asks', () => {
  const a = make(); a.open('Settings'); const e = a.open('EditProfile'); a.go(back(e)); assert.equal(a.at(), 'Main>Settings'); a.go(back()); assert.equal(a.at(), 'Main');
});
test('Saved, Back pressed at once, then the late closing: one page goes, not two', () => {
  const a = make(); a.open('Settings'); const e = a.open('EditProfile'); a.go(back()); assert.equal(a.at(), 'Main>Settings'); a.go(back(e)); assert.equal(a.at(), 'Main>Settings');
});
test('a page under another closes itself, not the one on top', () => {
  const a = make(); const s = a.open('Sparks'); a.open('ChatRoom'); a.go(back(s)); assert.equal(a.at(), 'Main>ChatRoom');
});
test('a late replace of a closed page opens nothing in the place of another', () => {
  const a = make(); a.open('Settings'); const e = a.open('EditProfile'); a.go(back()); a.go({ source: e, ...StackActions.replace('BusinessCampaign') }); assert.equal(a.at(), 'Main>Settings');
  const f = a.open('EditProfile'); a.go({ source: f, ...StackActions.replace('BusinessCampaign') }); assert.equal(a.at(), 'Main>Settings>BusinessCampaign', 'on top: as always');
});
test('a tab inside a page, the first page and the phone\'s own closing are untouched', () => {
  const a = make(); a.open('Settings'); a.go(back('Home-tab-key')); assert.equal(a.at(), 'Main', 'a tab is no page of this stack');
  assert.equal(a.go(back()), null, 'nothing to close'); const s = a.open('Settings'); a.open('ChatRoom');
  a.go({ ...StackActions.pop(1), source: s, target: a.key() }); assert.equal(a.at(), 'Main>ChatRoom', 'the phone says itself which page went');
});
test('one Home of each side: after a post, Back does not open the sent post, and nothing piles up', () => {
  const a = make(); a.open('NewPost'); a.go(CommonActions.navigate('Main', { screen: 'Home' })); assert.equal(a.at(), 'Main'); assert.equal(a.go(back()), null);
  a.open('ChatMain'); a.open('ChatRoom'); a.open('ChatMain'); assert.equal(a.at(), 'Main>ChatMain'); a.open('Main'); a.open('ChatMain'); a.open('Main'); assert.equal(a.at(), 'Main');
  a.open('Settings'); a.open('ChatMain'); assert.equal(a.at(), 'Main>Settings>ChatMain', 'the other side the first time: a page like any other');
});
test('the app\'s stack uses it', () => assert.match(readFileSync(new URL('../App.tsx', import.meta.url), 'utf8'), /<Stack\.Navigator[^\n]*UNSTABLE_router=\{onePageBack/));
