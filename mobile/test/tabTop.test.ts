// Seen on the owner's phone, 26 Dec: a tap on Home did nothing while the feed was scrolled. The bars sent the event, no page listened.
import { test } from 'node:test'; import assert from 'node:assert/strict'; import { readFileSync } from 'node:fs';
import { TabRouter } from '@react-navigation/routers';
import { listenTab } from '../src/lib/tabTop';
const nav = (type: string, focused: boolean) => { const f: any[] = []; return { f, addListener: (e: string, g: any) => { assert.equal(e, 'tabPress'); f.push(g); return () => { f.splice(f.indexOf(g), 1); }; }, isFocused: () => focused, getState: () => ({ type }) }; };
test('the tab one is on: to the top, once for each tap', () => { let n = 0; const v = nav('tab', true); const stop = listenTab(v, () => n++)!; v.f[0]({}); v.f[0](); assert.equal(n, 2); stop(); assert.equal(v.f.length, 0); });
test('coming from another tab: the page stays where it was', () => { let n = 0; const v = nav('tab', false); listenTab(v, () => n++); v.f[0]({}); assert.equal(n, 0); });
test('a tap that something else has answered already is left alone', () => { let n = 0; const v = nav('tab', true); listenTab(v, () => n++); v.f[0]({ defaultPrevented: true }); assert.equal(n, 0); });
test('a page on top of the tabs, and a page without navigation, listen to nothing', () => { const v = nav('stack', true); assert.equal(listenTab(v, () => {}), undefined); assert.equal(v.f.length, 0); assert.equal(listenTab(undefined, () => {}), undefined); });
test('the tabs of React Navigation really call themselves "tab"', () => { const r = TabRouter({}); const st = r.getInitialState({ routeNames: ['Home', 'Search'], routeParamList: {}, routeGetIdList: {} } as any); assert.equal(st.type, 'tab'); });
test('every page of both looks asks for it, and every bar sends it', () => {
  const s = (f: string) => readFileSync(new URL(`../src/${f}`, import.meta.url), 'utf8');
  assert.match(s('components/ScrollHost.tsx'), /listenTab\(nav, \(\) => topNow\.current\(\)\)/); assert.match(s('components/UI.tsx'), /useScrollHost\(/); assert.match(s('chat/ui.tsx'), /useScrollHost\(/);
  for (const f of ['navigation/TabBar.tsx', 'chat/ChatTabBar.tsx', 'navigation/tabPress.ts']) assert.match(s(f), /type: 'tabPress', target: r\.key/);
});
