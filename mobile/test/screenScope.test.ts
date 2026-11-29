import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import React from 'react';
import { createRoot } from 'react-dom/client';
import { moveTo, outOfScope, scope } from '../src/lib/accountScope.ts';
import { scoped } from '../src/lib/screenScope.ts';
// react-dom with a container that is only asked to exist: the components draw nothing.
const doc: any = { nodeType: 9, addEventListener() {}, createElement: () => ({}), defaultView: globalThis, documentElement: {} }; const box = (): any => ({ nodeType: 1, nodeName: 'DIV', tagName: 'DIV', namespaceURI: 'http://www.w3.org/1999/xhtml', ownerDocument: doc, addEventListener() {}, appendChild() {}, removeChild() {}, insertBefore() {}, childNodes: [], textContent: '' });
(globalThis as any).window ??= globalThis; (globalThis as any).HTMLIFrameElement ??= class {}; doc.activeElement = null; (globalThis as any).document ??= doc;
const wait = (ms: number) => new Promise(r => setTimeout(r, ms));
const sent: [string, string | null][] = []; const send = (what: string) => { if (!outOfScope()) sent.push([what, scope().account]); };
/** A screen with children that send in every kind of cleanup. */
const Leaf = ({ n }: { n: string }) => { React.useLayoutEffect(() => () => send(n + ' layout'), []); React.useEffect(() => () => send(n + ' effect'), []); return null; };
const Slow = scoped(() => { React.useInsertionEffect(() => () => send('screen insertion'), []); React.useLayoutEffect(() => () => send('screen layout'), []); React.useEffect(() => () => send('screen effect'), []); return React.createElement(React.Fragment, null, React.createElement(Leaf, { n: 'a' }), React.createElement(Leaf, { n: 'b' })); });
class Cls extends React.Component { componentWillUnmount() { send('class'); } render() { return null; } } const SlowCls = scoped(Cls);
const run = async (S: any, between: () => void) => { sent.length = 0; moveTo('A', () => {}); const root = createRoot(box()); root.render(React.createElement(React.Fragment, null, React.createElement(S, { key: 1 }), React.createElement('x-none' in {} ? 'i' : React.Fragment))); await wait(30); between(); root.render(null); await wait(30); return [...sent]; };
test('a screen unmounted 2 s after the change sends nothing as the new account', async () => { moveTo('A', () => {}); sent.length = 0; const root = createRoot(box()); root.render(React.createElement(Slow)); await wait(30); moveTo('B', () => {}); send('B itself, meanwhile'); await wait(2000); root.render(null); await wait(30); assert.deepEqual(sent, [['B itself, meanwhile', 'B']]); send('B after it'); assert.deepEqual(sent[1], ['B after it', 'B']); });
test('also a class component', async () => { assert.deepEqual(await run(SlowCls, () => moveTo('B', () => {})), []); });
test('A → B → A: the old screen is still out', async () => { assert.deepEqual(await run(Slow, () => { moveTo('B', () => {}); moveTo('A', () => {}); }), []); });
test('an ordinary unmount, same account: every cleanup sends', async () => { assert.equal((await run(Slow, () => {})).length, 7); });
test('after it the new account’s own screens send', async () => { await run(Slow, () => moveTo('B', () => {})); assert.equal(outOfScope(), false); });
test('every screen but sign-in is enclosed, call() and the socket ask', () => { const r = (f: string) => readFileSync(new URL('../' + f, import.meta.url), 'utf8'); const a = r('App.tsx'); assert.match(a, /\[k, scoped\(gate\(k, Comp\)\)\]/); for (const s of ['SocialTabs', 'ChatTabs', 'Onboarding']) assert.match(a, new RegExp(`component=\\{${s}S\\}`)); assert.match(r('src/lib/api.ts'), /if \(outOfScope\(\)\) throw accountChanged\(\);/); assert.match(r('src/lib/realtime.ts'), /if \(outOfScope\(\)\) return false;/); });
