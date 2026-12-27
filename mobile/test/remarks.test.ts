// R114 Remarks (server vibeloop2 b08baeed9): admin notes on an off/limited screen or feature, plain text, ≤280, only while features.remarks is ON.
import { test } from 'node:test'; import assert from 'node:assert/strict'; import { readFileSync } from 'node:fs';
import { remarkFor, MAX_REMARK } from '../src/lib/remarks';
const R = { screens: { Payments: 'Payments open after the legal check.' }, features: { chatExport: 'Coming soon' } };
test('OFF (default, missing, truthy non-true): no remark anywhere', () => {
  for (const f of [{}, null, { remarks: 'true' }, { remarks: 1 }]) assert.equal(remarkFor(f as any, R, { screen: 'Payments' }), null);
});
test('ON: the screen or feature note; a missing key or a non-string is no remark', () => {
  const on = { remarks: true };
  assert.equal(remarkFor(on, R, { screen: 'Payments' }), 'Payments open after the legal check.'); assert.equal(remarkFor(on, R, { feature: 'chatExport' }), 'Coming soon');
  assert.equal(remarkFor(on, R, { screen: 'Nope' }), null); assert.equal(remarkFor(on, { screens: { X: 5 } } as any, { screen: 'X' }), null); assert.equal(remarkFor(on, null, { screen: 'Payments' }), null);
});
test('plain text: control characters gone, capped at 280 characters without splitting a letter', () => {
  const on = { remarks: true };
  assert.equal(remarkFor(on, { screens: { X: ' a\u0000b\u001b[31m  ' } }, { screen: 'X' }), 'ab[31m');
  const long = 'த'.repeat(400); assert.equal([...remarkFor(on, { screens: { X: long } }, { screen: 'X' })!].length, MAX_REMARK);
  assert.equal(remarkFor(on, { screens: { X: '   ' } }, { screen: 'X' }), null);
});
test('shown only as <Text> on the Gate screen and both not-ready notices (never a link)', () => {
  const g = readFileSync(new URL('../src/components/Gate.tsx', import.meta.url), 'utf8'), ui = readFileSync(new URL('../src/components/UI.tsx', import.meta.url), 'utf8'), cu = readFileSync(new URL('../src/chat/ui.tsx', import.meta.url), 'utf8');
  assert.match(g, /remarkFor\(s\.cfg\.features as any, \(s\.cfg as any\)\.remarks, \{ screen: key \}\)/); const off = readFileSync(new URL('../src/components/OffNote.tsx', import.meta.url), 'utf8'); assert.match(g, /<OffNote [^\n]*remark=\{remark\}/); assert.match(off, /<Text testID="gate-remark"[^>]*>\{remark\}<\/Text>/); assert.doesNotMatch(off, /Linking/);
  for (const s of [ui, cu]) assert.match(s, /remarkFor\(c\.cfg\.features as any, \(c\.cfg as any\)\.remarks, \{ feature: featureKey \}\)/);
  for (const s of [g, ui, cu]) assert.doesNotMatch(s, /Linking\.openURL\(remark/);
});

test('money surfaces show the money switch remark (vibeloop5 priority): Money2 off screens; the members join card says nothing while joining is closed (owner 17 Dec: no word about paying)', () => {
  const m2 = readFileSync(new URL('../src/screens/Money2.tsx', import.meta.url), 'utf8'), ms = readFileSync(new URL('../src/screens/Memberships.tsx', import.meta.url), 'utf8');
  assert.match(m2, /<Remark feature="money" \/><\/Card><\/Screen>/); assert.match(ms, /on && money \? joinToSee/);
});

test('payouts, OneTap and the ads tile carry their switch remark (vibeloop5 list)', () => {
  const rd = (p: string) => readFileSync(new URL('../src/' + p, import.meta.url), 'utf8');
  assert.match(rd('screens/Payouts.tsx'), /featureKey="payouts"/); assert.match(rd('screens/OneTap.tsx'), /\{err && refused \? <Remark feature="oneTapOrders" \/>/); assert.match(rd('screens/OneTap.tsx'), /setRefused\(e\?\.status === 403\)/);
  assert.match(rd('screens/StudioHub.tsx'), /sub: !ads && adsRemark \? adsRemark : 'Promote your business on Glow'/);
});
