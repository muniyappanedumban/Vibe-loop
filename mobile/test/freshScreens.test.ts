import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { StackRouter, CommonActions } from '@react-navigation/routers';
import { freshScreens } from '../src/lib/freshScreens.ts';
const names = ['Main', 'ChatMain', 'SignIn', 'Chat', 'NewPost']; const opt: any = { routeNames: names, routeParamList: {}, routeGetIdList: {} };
const router: any = StackRouter({}); const start = () => router.getInitialState(opt); const go = (s: any, name: string, params?: any) => router.getStateForAction(s, CommonActions.navigate(name, params), opt);
/** As App does it, with the real router. */
const change = (s: any, to: string | null, module = 'social') => router.getRehydratedState(router.getStateForAction(s, CommonActions.reset({ index: 0, routes: freshScreens(s.routes[s.index], to, module) as any }), opt), opt);
test('a chat with half a message and a composer are gone, and nothing is mounted on', () => { let s = start(); s = go(s, 'Chat', { id: 'c1' }); s = go(s, 'NewPost', { text: 'half' }); const old = new Set(s.routes.map((r: any) => r.key)); const n = change(s, 'B'); assert.deepEqual(n.routes.map((r: any) => r.name), ['Main']); assert.ok(n.routes.every((r: any) => r.key && !old.has(r.key))); assert.equal(n.index, 0); });
test('the home screen itself is a new one too', () => { const s = start(); const n = change(s, 'B'); assert.equal(n.routes[0].name, 'Main'); assert.notEqual(n.routes[0].key, s.routes[0].key); });
test('Hush stays Hush; a sign-out ends at sign-in', () => { assert.equal(change(start(), 'B', 'chat').routes[0].name, 'ChatMain'); assert.equal(change(go(start(), 'Chat'), null).routes[0].name, 'SignIn'); });
test('adding an account: only the sign-in screen stays, still mounted, what was below it goes', () => { const s = go(go(start(), 'NewPost'), 'SignIn', { add: true }); const top = s.routes[s.index]; const n = change(s, 'B'); assert.equal(n.routes.length, 1); assert.equal(n.routes[0].key, top.key); assert.deepEqual(n.routes[0].params, { add: true }); });
test('a link or a notification for the new account opens after it', () => { const n = go(change(go(start(), 'Chat', { id: 'a' }), 'B'), 'Chat', { id: 'b' }); assert.deepEqual(n.routes.map((r: any) => [r.name, r.params?.id]), [['Main', undefined], ['Chat', 'b']]); });
test('App runs it in onLeave, so never for the same account and never at start', () => { const a = readFileSync(new URL('../App.tsx', import.meta.url), 'utf8'); assert.match(a, /onLeave\(\(\) => showFresh\(scope\(\)\.account\)\)/); assert.match(a, /setGoHome\(\(\) => showFresh\('home', false\)\)/); assert.match(a, /s\?\.routes\[s\.index \?\? 0\]/); });
