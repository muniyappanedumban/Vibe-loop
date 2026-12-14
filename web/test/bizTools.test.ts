import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { hookProblem, pageLink, readAuto, resultText } from '../src/bizToolsModel.ts';
test('automatic top-up: rupees become paise, and one clear message when an amount is wrong', () => {
  assert.deepEqual(readAuto('200', '500.50', '2000', 50000), { thresholdPaise: 20000, amountPaise: 50050, monthlyCapPaise: 200000 });
  assert.match(String(readAuto('', '500', '2000', 50000)), /balance/); assert.match(String(readAuto('200', '499', '2000', 50000)), /₹500/);
  assert.match(String(readAuto('200', '500', '499', 50000)), /one top-up/); assert.match(String(readAuto('200', '1e3', '2000', 50000)), /at least/);
});
test('event results read as words and the address must be https', () => {
  assert.deepEqual(resultText('delivered (200)'), { ok: true, text: 'Received' }); assert.equal(resultText('given up (500)').ok, false); assert.match(resultText('failed (500), tried again later').text, /again/);
  assert.equal(hookProblem('https://a.example/x'), ''); assert.match(hookProblem('http://a.example'), /https/); assert.match(hookProblem('a.example'), /full/);
  assert.equal(pageLink('https://api.example/', '/b/adv_1'), 'https://api.example/_site/b/adv_1');
});
test('each card is on its page and stays away while its switch is off', () => {
  const s = readFileSync(new URL('../src/bizTools.tsx', import.meta.url), 'utf8'), p = readFileSync(new URL('../src/pages.tsx', import.meta.url), 'utf8');
  for (const c of ['AutoTopup min', 'BusinessEvents', 'PublicPage']) assert.ok(p.includes(`<${c}`), c);
  assert.match(s, /\[403, 404, 405\]/); assert.match(s, /!q\.data\.switch/); assert.match(s, /!c\.open && !c\.on/);
});
