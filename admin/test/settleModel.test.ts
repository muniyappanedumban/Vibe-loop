import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { blank, body, doneSay, problem, toBank, whyWaiting } from '../src/settleModel.ts';
import { GATEWAYS } from '../src/payReady.ts';

const server = (f: string) => readFileSync(new URL(`../../backend/app/${f}`, import.meta.url), 'utf8'), T = '2026-12-26', ok = { ...blank(T), reference: 'setl_1', amount: '1,00,000', fees: '2,000', feeTax: '360' };
test('a payout is written down in paise, with what came to the bank', () => {
  assert.equal(problem(ok, T), ''); assert.equal(toBank(ok), 9764000); assert.deepEqual(body({ ...ok, utr: ' N123 ' }), { provider: 'razorpay', reference: 'setl_1', utr: 'N123', amount: 10000000, fees: 200000, feeTax: 36000, day: T });
  assert.equal(problem({ ...ok, fees: '', feeTax: '' }, T), ''); assert.equal(body({ ...ok, fees: '', feeTax: '0' }).fees, 0);
});
test('what is missing or wrong is said', () => {
  assert.match(problem({ ...ok, reference: 'ab' }, T), /number/); assert.match(problem({ ...ok, amount: '' }, T), /amount/); assert.match(problem({ ...ok, amount: '1.234' }, T), /amount/); assert.match(problem({ ...ok, fees: 'x' }, T), /GST/); assert.match(problem({ ...ok, fees: '1,00,000' }, T), /as big/); assert.match(problem({ ...ok, day: '2026-12-27' }, T), /day/);
});
test('the five companies are the server\'s, and its two reasons have words', () => {
  assert.ok(server('routes_finance_dash.py').includes(`^(${Object.keys(GATEWAYS).join('|')})$`)); for (const w of ['bad amounts', 'more than is waiting in gateway clearing']) assert.ok(server('settlements.py').includes(`"${w}"`));
  assert.notEqual(whyWaiting({ why: 'bad amounts' }), whyWaiting({ why: 'more than is waiting in gateway clearing' })); assert.match(doneSay({ duplicate: true }), /Nothing was changed/); assert.match(doneSay({ toBank: 9764000 }), /97,640/);
});
