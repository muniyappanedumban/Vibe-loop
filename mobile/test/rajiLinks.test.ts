import test from 'node:test'; import assert from 'node:assert/strict'; import fs from 'node:fs';
import { linkLine, taskOk, limitPaise, limitLine } from '../src/lib/rajiLinks.ts';
const t = (_k: string, en: string) => en; const inr = (p: number) => `₹${(p / 100).toFixed(2)}`;
test('a service row says the one true thing: closed, not linked (read-only), or linked since when', () => {
  assert.equal(linkLine({ id: 'google', name: 'G', linked: false, open: false }, t, () => 'x'), 'Not open yet');
  assert.match(linkLine({ id: 'google', name: 'G', linked: false, open: true }, t, () => 'x'), /^Not linked.*never send/);
  assert.equal(linkLine({ id: 'notion', name: 'N', linked: true, open: true, since: 5 }, t, () => '2 Dec'), 'Linked · 2 Dec');
  assert.equal(linkLine({ id: 'notion', name: 'N', linked: true, open: true, since: null }, t, () => 'x'), 'Linked');
});
test('a limit is one named task and an amount between one rupee and one lakh', () => {
  assert.equal(taskOk(' Train ticket '), true); assert.equal(taskOk('a'), false); assert.equal(taskOk('x'.repeat(61)), false); assert.equal(taskOk('pay <b>'), false);
  assert.equal(limitPaise('250'), 25000); assert.equal(limitPaise('1,00,000'), 10_000_000); assert.equal(limitPaise('100000.01'), null); assert.equal(limitPaise('0.5'), null); assert.equal(limitPaise('abc'), null);
  assert.equal(limitLine({ max: 25000, used: 0 }, inr, t), 'Not used yet · ₹250.00'); assert.equal(limitLine({ max: 25000, used: 10000 }, inr, t), 'Left ₹150.00 of ₹250.00'); assert.equal(limitLine({ max: 100, used: 500 }, inr, t), 'Left ₹0.00 of ₹1.00');
});
test('the Connected apps screen has both parts behind their own switches and sends nothing without the person', () => {
  const src = fs.readFileSync(new URL('../src/screens/RjiAi.tsx', import.meta.url), 'utf8'); const i = src.indexOf('export function RjiIntegrations'); const part = src.slice(i, src.indexOf('\n}\n', i));
  for (const s of ["rajiConnectors", "rajiSpendGuard", "'/rji/connectors'", "'/rji/spend-limit'", 'Linking.openURL', "call('DELETE', `/rji/connectors/", "call('DELETE', `/rji/spend-limit/", "'PUT', '/rji/spend-limit'"]) assert.ok(part.includes(s), s);
  assert.ok(!/password|OAuth|token/i.test(part.replace(/\$t\([^)]*\)/g, '')), 'no account words outside the app texts');
});
