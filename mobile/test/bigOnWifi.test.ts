import test from 'node:test'; import assert from 'node:assert/strict'; import { readFileSync } from 'node:fs';
import { BIG, waitsWifi } from '../src/lib/bigOnWifi.ts';
const file = (f: string) => readFileSync(new URL(`../src/${f}`, import.meta.url), 'utf8'), post = { kind: 'post', file: { size: BIG + 1 } };
test('a big post waits on mobile data only when the switch is on and the person asked for it', () => {
  assert.equal(waitsWifi(post, true, true, 'cellular'), true); assert.equal(waitsWifi(post, false, true, 'cellular'), false); assert.equal(waitsWifi(post, true, false, 'cellular'), false);
  for (const net of ['wifi', 'ethernet', 'unknown', null]) assert.equal(waitsWifi(post, true, true, net), false);
});
test('messages and small files go at once', () => { assert.equal(waitsWifi({ kind: 'msg', file: { size: BIG * 9 } }, true, true, 'cellular'), false); assert.equal(waitsWifi({ kind: 'spark', file: { size: BIG } }, true, true, 'cellular'), false); assert.equal(waitsWifi({ kind: 'post' }, true, true, 'cellular'), false); });
test('the outbox asks before it uploads, and the phone list asks nothing by itself', () => {
  assert.match(file('lib/outbox.ts'), /if \(heldForWifi\(it\)\) continue;/); const p = file('components/PhoneAllows.tsx'); assert.match(p, /useSwitch\('phoneAllows'\)/); assert.doesNotMatch(p.slice(p.indexOf('const look'), p.indexOf('const settings')), /\.ask\(/);
});
