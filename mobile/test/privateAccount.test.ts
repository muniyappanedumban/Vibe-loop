import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { readPrivate, savePrivate } from '../src/lib/privateAccount.ts';
import { untr } from './untr';
import * as __fs from 'node:fs';
const __RFS = (path: Parameters<typeof __fs.readFileSync>[0], _enc?: unknown) => untr(String(__fs.readFileSync(path, 'utf8')));   // English text whether or not extract-strings ran

function deps(answer: any, o: { switchTo?: string } = {}) {
  const calls: any[] = [], shown: any[] = []; let me = 'a';
  return { calls, shown, call: async (...a: any[]) => { calls.push(a); await null; if (o.switchTo) me = o.switchTo; if (answer instanceof Error) throw answer; return answer; }, account: () => me, show: (on: boolean) => { shown.push(on); } };
}
for (const on of [true, false]) {
  test(`reads what the server says: ${on}`, async () => assert.equal(await readPrivate(deps({ social_private: on })), on));
  test(`saves by the profile route: ${on}`, async () => { const d = deps({ social_private: on }); assert.equal(await savePrivate(d, on), on); assert.deepEqual(d.calls, [['PATCH', '/me/profile', { social_private: on }]]); assert.deepEqual(d.shown, [on]); });
  test(`shows the server's answer, not the wish: asked ${on}`, async () => { const d = deps({ social_private: !on }); assert.equal(await savePrivate(d, on), !on); assert.deepEqual(d.shown, [!on]); });
  test(`another account by now: ${on}`, async () => { const d = deps({ social_private: on }, { switchTo: 'b' }); assert.equal(await readPrivate(d), null); const e = deps({ social_private: on }, { switchTo: 'b' }); assert.equal(await savePrivate(e, on), null); assert.deepEqual(e.shown, []); });
}
for (const odd of [null, undefined, {}, { social_private: null }, { social_private: 'true' }, { social_private: 1 }, 'x', new Error('offline')]) test(`an answer that says nothing: ${odd instanceof Error ? 'failed' : JSON.stringify(odd)}`, async () => {
  assert.equal(await readPrivate(deps(odd)), null); const d = deps(odd); await assert.rejects(savePrivate(d, false)); assert.deepEqual(d.shown, []);
});
test('the screen: one switch, by the one route, and no switch that does nothing', () => {
  const trust = /export function Trust\([^)]*\)[\s\S]*?\n}\n/.exec(__RFS(new URL('../src/screens/Extras.tsx', import.meta.url), 'utf8'))![0];
  assert.match(trust, /savePrivate\(/); assert.match(trust, /readPrivate\(/);
  assert.equal(trust.split("'privateAccount'").length, 2); assert.match(trust, /if \(!online\(\)\) return st\.setPrivacy\('privateAccount', v\);/);      // only the demo, which has no server
  for (const k of ["'teenSpace'", "'msgRequests'", 'Teen Space', 'title="Message requests"']) assert.ok(!trust.includes(k), k);
  assert.match(trust, /'hideLikes'/); assert.match(trust, /'commentGuard'/);      // these two do something
});
test("Hush's switch keeps Glow's copy in step", () => {
  const me = __RFS(new URL('../src/chat/screens/Me.tsx', import.meta.url), 'utf8');
  assert.match(me, /savePrivate\(/); assert.doesNotMatch(me, /save\(\{ social_private/);
});
